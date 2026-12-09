# API

FastAPI serves interactive OpenAPI documentation at `/docs`.

- `GET /api/v1/health` — API and provider configuration state.
- `GET /api/v1/coverage` — explicit corpus coverage state.
- `POST /api/v1/citations/extract` — extracts occurrences without provider lookup.
- `POST /api/v1/citations/resolve` — extracts and attempts CourtListener lookup.
- `POST /api/v1/audits` — creates a persisted audit with citation occurrences; stores a hash, not the whole brief.
- `GET /api/v1/audits`, `GET /api/v1/audits/{id}`, and `GET /api/v1/audits/{id}/findings` — retrieves audits and evidence inventory.
- `POST /api/v1/audits/{id}/refresh` — resolves saved citation strings, never the submitted brief.
- `POST /api/v1/audits/{id}/decisions` — records a user's keep/drop/replace/investigate/pending decision.
- `POST /api/v1/reports` — renders an audit in JSON, CSV, or Markdown.
- `GET /api/v1/ingestion/jobs`, `POST /api/v1/ingestion/jobs`, and `GET /api/v1/ingestion/jobs/{id}/events` — tracks a background metadata-discovery job.
- `POST /api/v1/treatments/classify` — returns a conservative lexical signal with evidence.

Text bodies contain `text`, optional `jurisdiction`, and optional `as_of_date`. Maximum text is 64,000 characters. Persisted audits retain citation text and surrounding local context, not the complete source brief; these records carry an expiry date. Persistent routes require PostgreSQL. The ingestion HTTP job currently performs metadata discovery only; bulk download is an explicit CLI operation. API docs are served at `/docs`.
