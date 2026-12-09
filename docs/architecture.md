# Architecture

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
