# Deployment

## Local self-hosted stack

1. Copy `.env.example` to `.env`. Generate a random hexadecimal password with `openssl rand -hex 32` and set it as `POSTGRES_PASSWORD`; `DATABASE_URL` uses that value automatically. Keep `.env` private. Set `COURTLISTENER_API_TOKEN` only when provider operations require it and the intended use complies with provider terms.
2. Start the local stack with `docker compose up --build --detach`.
3. Open `http://localhost:${WEB_PORT:-13010}`. The default host ports are 13010 (web), 18000 (API), 15432 (PostgreSQL), and 16379 (Redis). Set the corresponding port variables in `.env` if a port is already in use. PostgreSQL and Redis bind to loopback. Compose starts the web app, API, PostgreSQL with pgvector, Redis, a Celery worker, and a scheduler. The API runs Alembic migrations before starting.

The compose volumes preserve database and Redis data. Back up PostgreSQL with `pg_dump` and restore into a stopped or freshly initialized database using `pg_restore`; preserve dataset manifests and raw-source checksums separately. There is no reverse proxy configuration in this build; deploy behind an HTTPS reverse proxy and restrict API access before using it with multiple researchers.

This release supports local single-user operation. Authenticated multi-user sessions, CSRF protection, workspace authorization, user-requested deletion, and production rate limiting are not implemented. Do not expose this stack to shared users or deploy it as a public service. Production deployment requires those controls, managed secrets, an HTTPS reverse proxy, backups, and a security review.

## Direct development

Install Python and JavaScript dependencies with `uv sync --group dev` and `pnpm install --frozen-lockfile`. Configure `DATABASE_URL` with the same PostgreSQL password used by the Compose database. Start PostgreSQL and Redis using Compose, then run `uv run alembic upgrade head`, `uv run uvicorn services.api.main:app --port 8000`, and `uv run celery -A services.worker.celery_app:celery_app worker --loglevel=INFO -Q precedent` in separate terminals. Start the web app with `pnpm dev`.

The API remains usable for one-shot citation extraction when no database is configured. Persistent audits and ingestion jobs return a clear service-unavailable error without PostgreSQL. External citation resolution needs CourtListener access and may require a token. Corpus loading is an explicit operator action; the application does not silently download the multi-gigabyte data snapshot.
