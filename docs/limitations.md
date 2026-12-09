# Limitations

Precedent is an evidence-first citation research application. Saved audits and review decisions require PostgreSQL. An audit is not a complete treatment or jurisdictional validity assessment.

## Available capabilities

- Normalized SQLAlchemy schema and Alembic migration for courts, clusters, opinions, citation mentions, treatment events, workspaces, audits, decisions, ingestion checkpoints, snapshots, and source documents.
- PostgreSQL/pgvector-capable Docker Compose stack plus Redis and Celery worker.
- Persistent audit and findings API; the source brief is hashed and not stored wholesale. Citation strings and local context windows are retained to support research review.
- User decisions and JSON/CSV/Markdown report rendering.
- Court directory import from REST v4; BZ2/CSV streaming, opt-in byte-budgeted resumable snapshot download, schema checks, bounded cluster import, and metadata job tracking.
- Treatment rules distinguish direct overruling signals from dissent/party language and second-hand reports that require corroboration.

## Still incomplete

- Provider access requires a configured CourtListener API token when required by the upstream service.
- The 2026-06-30 source has not been downloaded or schema inspected; no opinions or treatment counts are included in the distribution.
- The background worker currently checks source metadata only. Bulk import runs through CLI, and job pause/resume, durable per-record checkpoints, quarantine, snapshot publication and incremental sync remain incomplete.
- Case history, automated citing-opinion retrieval, evidence-level treatment-pair analysis, proposition assessment, configurable court hierarchy, search, semantic embeddings, alternatives, citation graph, watchlists, alerts, and additional research views remain incomplete.
- Multi-user authentication, workspace isolation, CSRF, rate limits, secure session management, scheduled retention deletion, and production deployment hardening are not implemented. Do not expose this local stack to shared users.
- Search and evaluation gold data are not included; no measured evaluation scores are available.
- Automated reports currently support citation inventory with stored candidate sources and decisions; they do not contain treatment findings, alternative authority analysis, or PDF/HTML rendering.
- Full opinion text is not downloaded. No fake cases, findings, statistics, benchmarks, or user data are seeded.

Automated outputs are research aids. They do not determine whether a case is valid or “good law.” Verify each finding against its cited judicial source.
