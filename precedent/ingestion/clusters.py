from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from precedent.courtlistener.client import CourtListenerError, resolve_dockets
from precedent.db import make_engine, session_factory
from precedent.ingestion.bulk import IngestionError, stream_cluster_rows
from precedent.models import Court, Docket, OpinionCluster
from precedent.settings import settings


def _court_id(value: Any) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    if "/" in value:
        path = urlparse(value).path.rstrip("/")
        return path.rsplit("/", 1)[-1] if path else None
    return value


def ingest_clusters(
    path: Path,
    court_id: str,
    date_from: date,
    date_to: date,
    limit: int,
    dry_run: bool = False,
    request_budget: int | None = None,
) -> dict[str, Any]:
    """Import selected cluster metadata after court is obtained from its docket."""
    if limit < 1:
        raise IngestionError("--limit must be a positive number")
    budget = settings.api_request_budget if request_budget is None else request_budget
    if budget < 0:
        raise IngestionError("API request budget cannot be negative")
    if not dry_run and not settings.database_url:
        raise IngestionError("DATABASE_URL is required unless --dry-run is used")
    factory = session_factory(make_engine()) if settings.database_url and not dry_run else None
    docket_cache: dict[int, dict[str, Any]] = {}
    scanned = rejected = imported = requests_made = 0
    budget_exhausted = False
    for chunk in stream_cluster_rows(path):
        candidates: list[tuple[dict[str, str], date, int]] = []
        for row in chunk:
            scanned += 1
            try:
                filed = date.fromisoformat(row["date_filed"][:10])
                docket_key = int(row["docket_id"])
                int(row["id"])
            except (KeyError, TypeError, ValueError):
                rejected += 1
                continue
            if not date_from <= filed <= date_to:
                continue
            candidates.append((row, filed, docket_key))

        docket_ids = list(dict.fromkeys(item[2] for item in candidates))
        if factory and docket_ids:
            with factory() as session:
                for docket in session.query(Docket).filter(Docket.id.in_(docket_ids)).all():
                    docket_cache[docket.id] = {
                        "id": docket.id,
                        "court": docket.court_id,
                        "case_name": docket.case_name,
                        "docket_number": docket.docket_number,
                        "date_filed": str(docket.date_filed) if docket.date_filed else None,
                        "absolute_url": docket.source_url,
                        "metadata_json": docket.metadata_json,
                    }
        missing = [item for item in docket_ids if item not in docket_cache]
        remaining = max(0, budget - requests_made)
        newly_resolved: list[dict[str, Any]] = []
        if missing and remaining:
            try:
                newly_resolved, used = asyncio.run(resolve_dockets(missing, remaining))
            except CourtListenerError as exc:
                raise IngestionError(str(exc)) from exc
            requests_made += used
            for docket in newly_resolved:
                resolved_court_id = _court_id(docket.get("court"))
                docket_cache[int(docket["id"])] = {
                    **docket,
                    "court": resolved_court_id,
                    "metadata_json": docket,
                }

        if missing and requests_made >= budget and len(newly_resolved) < len(missing):
            budget_exhausted = True

        matched: list[tuple[dict[str, str], date, int, dict[str, Any]]] = []
        for row, filed, docket_key in candidates:
            docket = docket_cache.get(docket_key)
            if docket is None:
                rejected += 1
                continue
            source_court = _court_id(row.get("court_id")) or _court_id(docket.get("court"))
            if source_court == court_id:
                matched.append((row, filed, docket_key, docket))
        matched = matched[: max(0, limit - imported)]

        if factory and (newly_resolved or matched):
            with factory.begin() as session:
                for docket in newly_resolved:
                    resolved_court_id = _court_id(docket.get("court"))
                    if resolved_court_id and session.get(Court, resolved_court_id) is None:
                        raise IngestionError(
                            f"Court {resolved_court_id} is missing from the imported official court directory; run 'precedent ingest courts' first"
                        )
                    docket_row = session.get(Docket, int(docket["id"]))
                    if docket_row is None:
                        docket_row = Docket(id=int(docket["id"]))
                        session.add(docket_row)
                    docket_row.court_id = resolved_court_id
                    docket_row.case_name = docket.get("case_name")
                    docket_row.docket_number = docket.get("docket_number")
                    raw_date = docket.get("date_filed")
                    try:
                        docket_row.date_filed = date.fromisoformat(raw_date[:10]) if raw_date else None
                    except (TypeError, ValueError):
                        docket_row.date_filed = None
                    docket_row.source_url = docket.get("absolute_url")
                    docket_row.source_version = settings.courtlistener_base_url
                    docket_row.metadata_json = docket.get("metadata_json", {})
                for row, filed, docket_key, docket in matched:
                    resolved_court_id = _court_id(row.get("court_id")) or _court_id(docket.get("court"))
                    if resolved_court_id != court_id:
                        continue
                    cluster_id = int(row["id"])
                    cluster = session.get(OpinionCluster, cluster_id)
                    if cluster is None:
                        cluster = OpinionCluster(id=cluster_id)
                        session.add(cluster)
                    cluster.docket_id = docket_key
                    cluster.court_id = court_id
                    cluster.case_name = row.get("case_name") or None
                    cluster.date_filed = filed
                    cluster.precedential_status = row.get("precedential_status") or None
                    cluster.source_url = row.get("absolute_url") or None
                    cluster.source_version = "2026-06-30"
                    cluster.metadata_json = {"source_snapshot": "2026-06-30"}
        imported += len(matched)
        if imported >= limit or budget_exhausted:
            break

    status = "request_budget_exhausted" if budget_exhausted else (
        "validated" if dry_run else "imported"
    )
    return {
        "source": str(path),
        "court": court_id,
        "date_range": [str(date_from), str(date_to)],
        "records_scanned": scanned,
        "records_validated": imported,
        "records_imported": 0 if dry_run else imported,
        "records_rejected": rejected,
        "docket_metadata_requests": requests_made,
        "request_budget": budget,
        "limit": limit,
        "dry_run": dry_run,
        "status": status,
    }
