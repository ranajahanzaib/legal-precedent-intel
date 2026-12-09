# Deployment

## Local self-hosted stack

1. Copy `.env.example` to `.env`. Set a `COURTLISTENER_API_TOKEN` for provider API operations. The included PostgreSQL password is for loopback development only; change it and the compose service credentials before any shared deployment.
2. Start the local stack with `docker compose up --build`.
3. Open `http://localhost:${WEB_PORT:-13010}`. Set `WEB_PORT`, `API_PORT`, `POSTGRES_PORT`, or `REDIS_PORT` in `.env` if a host port is already in use. Defaults are 13010, 18000, 15432, and 16379; PostgreSQL and Redis are bound to loopback. Compose starts web, API, PostgreSQL with pgvector support, Redis, a Celery worker, and a scheduler. The API runs Alembic migrations before starting.

The compose volumes preserve database and Redis data. Back up PostgreSQL with `pg_dump` and restore into a stopped or freshly initialized database using `pg_restore`; preserve dataset manifests and raw-source checksums separately. There is no reverse proxy configuration in this build; deploy behind an HTTPS reverse proxy and restrict API access before using it with multiple researchers.

The web/API currently support local single-user operation. Authenticated multi-user sessions, CSRF protections, workspace authorization, deletion automation and production rate limiting are not implemented, so the stack is not ready for shared or commercial deployment. The sample database credentials and session secret are not production secrets.

## Direct development

Install Python dependencies with `uv sync`, start PostgreSQL and Redis using Compose, then run `uv run alembic upgrade head`, `uv run uvicorn services.api.main:app --port 8000`, and `uv run celery -A services.worker.celery_app:celery_app worker --loglevel=INFO -Q precedent` in separate terminals. Run the web app with `pnpm install && pnpm dev`.

The API remains usable for one-shot citation extraction when no database is configured. Persistent audits and ingestion jobs return a clear service-unavailable error without PostgreSQL. External citation resolution needs CourtListener access and may require a token. Corpus loading is an explicit operator action; the application does not silently download the multi-gigabyte data snapshot.
