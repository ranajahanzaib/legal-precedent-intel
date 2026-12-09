# API

FastAPI serves interactive OpenAPI documentation at `/docs`.

- `GET /api/v1/health` — API and provider configuration state.
- `GET /api/v1/coverage` — explicit corpus coverage state.
- `POST /api/v1/citations/extract` — extracts occurrences without provider lookup.
- `POST /api/v1/citations/resolve` — extracts and attempts CourtListener lookup.
- `POST /api/v1/treatments/classify` — returns a conservative lexical signal with evidence.

Text bodies contain `text`, optional `jurisdiction`, and optional `as_of_date`. Maximum text is 64,000 characters. Audit text is not persisted.
