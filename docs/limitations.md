# Limitations

The current implementation is an evidence-first local foundation, not a complete legal research platform. It supports stored citation inventories and human decisions when PostgreSQL is configured, but an audit is not a complete treatment or jurisdictional validity assessment.

## Implemented in this continuation

- Core normalized SQLAlchemy schema and Alembic migration for courts, clusters, opinions, citation mentions, treatment events, workspaces, audits, decisions, ingestion checkpoints, snapshots, and source documents.
- PostgreSQL/pgvector-capable Docker Compose stack plus Redis and Celery worker.
- Persistent audit and findings API; the source brief is hashed and not stored wholesale. Citation strings and local context windows are retained to support research review.
- User decisions and JSON/CSV/Markdown report rendering.
- Court directory import from REST v4; BZ2/CSV streaming, opt-in byte-budgeted resumable snapshot download, schema checks, bounded cluster import, and metadata job tracking.
- Treatment rules distinguish direct overruling signals from dissent/party language and second-hand reports that require corroboration.

## Still incomplete

- No CourtListener token is configured here; external lookup and court-directory import cannot be authenticated or verified in this environment.
- The 2026-06-30 source has not been downloaded or schema inspected; no opinions or treatment counts are indexed.
- The background worker currently checks source metadata only. Bulk import runs through CLI, and job pause/resume, durable per-record checkpoints, quarantine, snapshot publication and incremental sync remain incomplete.
- Case history, automated citing-opinion retrieval, evidence-level treatment pair analysis, proposition assessment, configurable court hierarchy, search, semantic embeddings, alternatives, citation graph, watchlists, alerts, and the planned research routes remain incomplete.
- Multi-user authentication, workspace isolation, CSRF, rate limits, secure session management, scheduled retention deletion, and production deployment hardening are not implemented. Do not expose this local stack to shared users.
- The schemas do not yet cover every entity listed in PLAN.md; search and evaluation gold data do not exist; no measured evaluation scores are available.
- Automated reports currently support citation inventory with stored candidate sources and decisions; they do not contain treatment findings, alternative authority analysis, or PDF/HTML rendering.
- Full opinion text is not downloaded. No fake cases, findings, statistics, benchmarks, or user data are seeded.

This is a working citation extraction and on-demand resolution prototype, not the complete system described in `PLAN.md`. It does not yet have a relational database, resumable bulk ingestion, persisted workspaces, direct procedural history, treatment pair retrieval, proposition-level analysis, court hierarchy, semantic search, replacement authorities, interactive graph, watchlists, scheduled alerts, PDF/HTML/CSV report generation, role-based authentication, data deletion controls, evaluation dashboard, production security hardening, or the requested responsive visual verification. JSON export is a client-generated inventory, not an official report. No legal validity or “good law” conclusion is produced.
