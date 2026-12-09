# Architecture

The current local system is divided into presentation, API, transaction storage, provider, and task queue boundaries. PostgreSQL stores audit metadata, citation spans, manual review decisions, normalized court and opinion records, treatment events, ingestion jobs, and dataset manifests. Redis carries Celery jobs. The API performs brief parsing locally and sends only individual extracted citation strings to CourtListener. Bulk data processing is a separate CLI path; the worker currently handles metadata discovery and does not claim a corpus import is complete.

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

Precedent separates the browser, API, provider adapter, and deterministic rule module. The API receives one audit request, extracts reporter citations with Eyecite, resolves them through the CourtListener citation-lookup endpoint when enabled, and returns candidate clusters without guessing. No audit text or decision is persisted by the current local service.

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

The initial implementation is a local, stateless vertical slice. PostgreSQL, Redis, a worker queue, workspace isolation, and a published analytics snapshot are not wired into runtime. Do not read the aspirational architecture in `PLAN.md` as evidence that those components are operating.
