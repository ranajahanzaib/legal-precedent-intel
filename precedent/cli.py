import argparse
import asyncio
import json
from datetime import date
from pathlib import Path

from precedent.citations.extract import extract_citations
from precedent.courtlistener.client import CourtListenerError, list_courts, lookup_citations
from precedent.ingestion.bulk import (
    IngestionError,
    discover,
    download,
    write_manifest,
)
from precedent.ingestion.clusters import ingest_clusters


def main() -> None:
    parser = argparse.ArgumentParser(prog="precedent")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Show local configuration status")
    audit = sub.add_parser("audit", help="Extract and resolve citations from a text file")
    audit.add_argument("--file", required=True)
    audit.add_argument("--court", default="ca9")
    data = sub.add_parser("data", help="Discover or explicitly download official source snapshots")
    data_sub = data.add_subparsers(dest="data_command", required=True)
    discover_cmd = data_sub.add_parser("discover", help="Check configured snapshot metadata only")
    discover_cmd.add_argument("--snapshot", default="2026-06-30")
    download_cmd = data_sub.add_parser("download", help="Resumably download a bulk source (multi-GB)")
    download_cmd.add_argument("--snapshot", default="2026-06-30")
    download_cmd.add_argument("--output", type=Path, required=True)
    download_cmd.add_argument("--allow-large-download", action="store_true", required=True)
    ingest = sub.add_parser("ingest", help="Stream and validate a downloaded cluster CSV")
    ingest.add_argument("kind", choices=["clusters", "courts"])
    ingest.add_argument("--file", type=Path)
    ingest.add_argument("--court", default="ca9")
    ingest.add_argument("--from", dest="start_date", type=date.fromisoformat, default=date(2020, 1, 1))
    ingest.add_argument("--to", dest="end_date", type=date.fromisoformat, default=date(2026, 12, 31))
    ingest.add_argument("--limit", type=int, default=5000)
    ingest.add_argument("--request-budget", type=int)
    ingest.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.command == "doctor":
        from precedent.settings import settings

        print(
            json.dumps(
                {
                    "api": "ready",
                    "provider_token_configured": bool(settings.provider_token),
                    "storage": "postgresql configured" if settings.database_url else "transient local mode",
                },
                indent=2,
            )
        )
        return
    if args.command == "data":
        from precedent.settings import settings

        try:
            metadata = (discover(args.snapshot) if args.data_command == "discover" else
                        download(args.snapshot, args.output, settings.max_download_bytes,
                                 args.allow_large_download))
        except (IngestionError, OSError) as exc:
            raise SystemExit(str(exc)) from exc
        manifest = Path(settings.data_directory) / "manifests" / f"{args.snapshot}-opinion-clusters.metadata.json"
        if args.data_command == "download":
            write_manifest(manifest, metadata)
            if settings.database_url:
                from datetime import UTC, datetime

                from precedent.db import make_engine, session_factory
                from precedent.models import DatasetSnapshot

                factory = session_factory(make_engine())
                with factory.begin() as session:
                    source = metadata["source_url"]
                    snapshot_date = date.fromisoformat(args.snapshot)
                    record = session.query(DatasetSnapshot).filter_by(
                        source_url=source, snapshot_date=snapshot_date
                    ).one_or_none()
                    if record is None:
                        record = DatasetSnapshot(source_url=source, snapshot_date=snapshot_date)
                        session.add(record)
                    record.retrieved_at = datetime.now(UTC)
                    record.sha256 = metadata["sha256"]
                    record.status = "downloaded"
                    record.manifest = metadata
        print(json.dumps(metadata, indent=2))
        return
    if args.command == "ingest":
        from precedent.db import make_engine, session_factory
        from precedent.models import Court
        from precedent.settings import settings

        if args.kind == "courts":
            try:
                courts = asyncio.run(list_courts())
            except CourtListenerError as exc:
                raise SystemExit(str(exc)) from exc
            if args.dry_run:
                print(json.dumps({"records_scanned": len(courts), "dry_run": True,
                                  "source": "CourtListener REST v4 courts"}, indent=2))
                return
            if not settings.database_url:
                raise SystemExit("DATABASE_URL is required unless --dry-run is used")
            factory = session_factory(make_engine())
            imported = 0
            with factory.begin() as session:
                for source in courts:
                    court_id = str(source.get("id") or "")
                    name = str(source.get("full_name") or "")
                    if not court_id or not name:
                        continue
                    court = session.get(Court, court_id)
                    if court is None:
                        court = Court(id=court_id, name=name)
                        session.add(court)
                    court.name = name
                    jurisdiction = source.get("jurisdiction")
                    court.jurisdiction = jurisdiction if isinstance(jurisdiction, str) else None
                    court.source_url = source.get("absolute_url")
                    court.metadata_json = source
                    imported += 1
            print(json.dumps({"records_scanned": len(courts), "records_imported": imported,
                              "source": "CourtListener REST v4 courts", "status": "imported"}, indent=2))
            return
        if not args.file:
            raise SystemExit("--file is required for cluster ingestion")
        try:
            result = ingest_clusters(args.file, args.court, args.start_date, args.end_date,
                                     args.limit, args.dry_run, args.request_budget)
        except (IngestionError, OSError) as exc:
            raise SystemExit(str(exc)) from exc
        print(json.dumps(result, indent=2))
        return
    text = Path(args.file).read_text(encoding="utf-8")
    extracted = extract_citations(text)
    print(json.dumps({"extracted": extracted, "court": args.court}, indent=2))
    citation_query = " ".join(dict.fromkeys(item["text"] for item in extracted))
    if not citation_query:
        print(json.dumps([], indent=2))
        return
    try:
        print(json.dumps(asyncio.run(lookup_citations(citation_query)), indent=2))
    except CourtListenerError as exc:
        raise SystemExit(str(exc)) from exc
