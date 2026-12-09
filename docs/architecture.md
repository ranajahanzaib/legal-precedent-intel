# Architecture

The application separates the web interface, API, transactional storage, provider integration, and background processing. PostgreSQL stores audit metadata, citation spans, review decisions, normalized court and opinion records, treatment events, ingestion jobs, and dataset manifests. Redis carries Celery jobs. The API parses brief text locally and sends only extracted citation strings to CourtListener when external lookup is enabled. Bulk data processing runs through the CLI; the worker handles metadata-discovery jobs.

```mermaid
flowchart LR
  Browser[Next.js workbench] --> API[FastAPI]
  API --> Eyecite[Eyecite extraction]
  API --> Rules[Versioned treatment rules]
  API --> PG[(PostgreSQL)]
  API --> Redis[(Redis)]
  Redis --> Celery[Celery worker]
  Celery --> CL[Official CourtListener source]
  CLI[Precedent CLI] --> CL
  CLI --> PG
```

The API extracts reporter citations with Eyecite, resolves them through the CourtListener citation-lookup endpoint when enabled, and returns candidate clusters without guessing. When PostgreSQL is configured, saved audits retain citation text, bounded context windows, a source-text hash, and review decisions; the full source brief is not persisted.

```mermaid
flowchart LR
  U[Researcher] --> W[Next.js workbench]
  W -->|private audit request| A[FastAPI]
  A --> E[Eyecite extraction]
  A --> C[Provider adapter]
  C --> CL[CourtListener REST v4]
  A --> R[Versioned treatment rules]
  A --> W
```

The installed stack includes PostgreSQL, Redis, a Celery worker, and a scheduler. The database schema includes workspace records, but authenticated multi-user isolation is not implemented. No analytical snapshot or judicial opinion corpus is bundled.
