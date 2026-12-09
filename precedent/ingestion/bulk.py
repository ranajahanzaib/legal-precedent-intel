from __future__ import annotations

import bz2
import csv
import hashlib
import json
import os
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

SNAPSHOTS = {
    "2026-06-30": {
        "url": "https://com-courtlistener-storage.s3-us-west-2.amazonaws.com/bulk-data/opinion-clusters-2026-06-30.csv.bz2",
        "expected_bytes": 2457231057,
    }
}


class IngestionError(RuntimeError):
    pass


def discover(snapshot: str = "2026-06-30") -> dict[str, Any]:
    try:
        source = SNAPSHOTS[snapshot]
    except KeyError as exc:
        raise IngestionError(f"Unsupported configured snapshot: {snapshot}") from exc
    response = httpx.head(source["url"], follow_redirects=True, timeout=30)
    response.raise_for_status()
    size = int(response.headers.get("content-length", "0"))
    return {
        "source_url": source["url"], "snapshot_date": snapshot,
        "available": True, "content_length": size,
        "expected_content_length": source["expected_bytes"],
        "length_matches_manifest": size == source["expected_bytes"],
        "etag": response.headers.get("etag"),
        "last_modified": response.headers.get("last-modified"),
        "accept_ranges": response.headers.get("accept-ranges"),
        "checked_at": datetime.now(UTC).isoformat(),
        "schema_verified": False,
    }


def download(snapshot: str, destination: Path, max_bytes: int = 0,
             allow_large_download: bool = False) -> dict[str, Any]:
    """Resumable range download. Large files require explicit opt-in and a byte budget."""
    if not allow_large_download:
        raise IngestionError("Pass --allow-large-download to opt into this multi-gigabyte snapshot")
    metadata = discover(snapshot)
    size = metadata["content_length"]
    if size <= 0:
        raise IngestionError("Provider did not report a valid content length")
    if max_bytes <= 0 or size > max_bytes:
        raise IngestionError(f"Snapshot is {size} bytes; set MAX_DOWNLOAD_BYTES to a sufficient positive limit")
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".part")
    etag_path = partial.with_suffix(partial.suffix + ".etag")
    offset = partial.stat().st_size if partial.exists() else 0
    headers = {"Range": f"bytes={offset}-"} if offset else {}
    mode = "ab" if offset else "wb"
    digest = hashlib.sha256()
    if offset:
        with partial.open("rb") as existing:
            for block in iter(lambda: existing.read(1024 * 1024), b""):
                digest.update(block)
    with httpx.stream("GET", metadata["source_url"], headers=headers,
                      follow_redirects=True, timeout=None) as response:
        if offset and response.status_code != 206:
            partial.unlink(missing_ok=True)
            etag_path.unlink(missing_ok=True)
            raise IngestionError("Server did not honor range resume; partial file removed; retry download")
        response.raise_for_status()
        content_range = response.headers.get("content-range", "")
        if offset and not content_range.startswith(f"bytes {offset}-"):
            partial.unlink(missing_ok=True)
            etag_path.unlink(missing_ok=True)
            raise IngestionError("Server returned an invalid byte range; partial file removed")
        response_etag = response.headers.get("etag", "")
        if offset and etag_path.exists() and etag_path.read_text(encoding="utf-8") != response_etag:
            partial.unlink(missing_ok=True)
            etag_path.unlink(missing_ok=True)
            raise IngestionError("Source ETag changed during resume; partial file removed")
        if response_etag:
            etag_path.write_text(response_etag, encoding="utf-8")
        with partial.open(mode) as target:
            for block in response.iter_bytes(1024 * 1024):
                target.write(block)
                digest.update(block)
                if target.tell() > max_bytes:
                    raise IngestionError("Download exceeded configured byte budget")
    total = partial.stat().st_size
    if total != size:
        raise IngestionError(f"Partial download retained for resume ({total}/{size} bytes)")
    checksum = digest.hexdigest()
    partial.replace(destination)
    etag_path.unlink(missing_ok=True)
    return {**metadata, "retrieved_at": datetime.now(UTC).isoformat(), "sha256": checksum,
            "downloaded_bytes": total, "status": "downloaded"}


def stream_cluster_rows(path: Path, chunk_size: int = 1000) -> Iterator[list[dict[str, str]]]:
    """Stream BZ2 CSV rows and fail on unknown schema rather than importing wrong columns."""
    with bz2.open(path, "rt", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        fields = set(reader.fieldnames or ())
        # CourtListener's opinion-cluster bulk table has no court_id column; the
        # linked docket is the official source for court membership.
        required = {"id", "date_filed", "case_name", "docket_id"}
        if not required.issubset(fields):
            raise IngestionError(f"Cluster schema missing required fields: {sorted(required - fields)}")
        chunk: list[dict[str, str]] = []
        for row in reader:
            chunk.append(row)
            if len(chunk) == chunk_size:
                yield chunk
                chunk = []
        if chunk:
            yield chunk


def write_manifest(path: Path, metadata: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)
