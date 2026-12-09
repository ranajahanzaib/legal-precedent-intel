# Ingestion

The repository now has a bounded source-discovery, resumable bulk-download, BZ2/CSV streaming, court-directory import, and cluster-import path. It does not claim that a corpus is ingested: the official 2026-06-30 cluster file has not been downloaded in this environment and no opinion or treatment counts are reported as indexed.

## Source workflow

1. `precedent data discover --snapshot 2026-06-30` sends a metadata-only HEAD request and checks the expected content length.
2. Set a positive `MAX_DOWNLOAD_BYTES` budget and run `precedent data download --snapshot 2026-06-30 --output datasets/raw/opinion-clusters-2026-06-30.csv.bz2 --allow-large-download`. The `.part` file is retained after interruptions and resumed with an HTTP Range request. A complete SHA-256 and manifest are written only after the expected byte count is reached.
3. Run `precedent ingest courts` with provider access and a configured database. Court rows come from CourtListener REST v4; missing court records are never synthesized.
4. Run `precedent ingest clusters --file ... --court ca9 --from 2020-01-01 --to 2026-12-31 --limit 5000 --dry-run` to validate selected rows before writing. Remove `--dry-run` to insert idempotently into PostgreSQL. Import refuses to proceed if the official court row has not been loaded.

The official cluster CSV schema does not contain a `court_id` field. It contains an `id` and `docket_id`; the importer resolves docket metadata through documented REST v4 docket detail requests and reads the court relationship there. It does not assume cluster IDs and opinion IDs are interchangeable. The imported official court directory is required before clusters can be committed. Each run obeys `API_REQUEST_BUDGET`; resolved docket relationships are persisted, so a later run skips already-resolved docket IDs and continues through the source. Use `--request-budget` only when the configured budget is insufficient and the provider's limits permit it.

The importer uses streaming BZ2 decompression and bounded CSV chunks. A failed transaction leaves earlier committed batches intact; rerunning uses upstream IDs and updates existing records. Unknown schema fields are retained only as source metadata where mapped; required identity, docket, and date fields are validated before insertion. The actual 2026-06-30 CSV has not been downloaded or parsed here, so the importer has only been exercised against a compact fixture and remains subject to snapshot-specific schema validation.

The endpoint `POST /api/v1/ingestion/jobs` queues metadata discovery only. Large downloads remain a CLI action requiring an explicit flag and byte budget. The worker updates persistent job status, but currently does not run the bulk download/import stages on its own. Pause controls, failed-record quarantine and whole-snapshot atomic publication remain incomplete. Cluster import can resume by rerunning; it re-streams the compressed CSV from the beginning and uses persisted docket IDs to avoid repeating completed API lookups.

Never download the national full-text opinions archive or national dockets by default. The 2026-06-30 cluster snapshot alone is approximately 2.46 GB compressed. The provider describes bulk exports as UTF-8 CSV snapshots, generated table-by-table rather than as a transactionally consistent whole-database snapshot; downstream imports must tolerate missing related rows. See [CourtListener bulk data documentation](https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data).
