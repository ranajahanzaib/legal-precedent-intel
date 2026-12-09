# Precedent

**Know the authority behind every argument.** Precedent is an evidence-first citation research workspace. It extracts reporter citations, attempts resolution through CourtListener, preserves ambiguous candidates for human review, and exports a review inventory.

> This platform identifies judicial treatment within available sources. Findings may be incomplete and require independent legal verification.

## Current implementation

This repository provides the research workbench, FastAPI service, citation extraction and on-demand resolution, database-backed audit records, manually recorded review decisions, JSON/CSV/Markdown audit reports, a versioned treatment-signal classifier, core PostgreSQL models and Alembic migration, a Celery/Redis metadata job, and a resumable BZ2/CSV source pipeline. Whole brief text is hashed but not stored in persistent audits; only extracted citation text and local context windows are retained until their configured expiry. External lookup sends citation strings only.

The requested Ninth Circuit corpus is **not ingested**; no counts or treatment statistics are claimed. The 2026-06-30 cluster object was metadata-verified at 2,457,231,057 bytes; its contents and schema remain unverified. Corpus download is opt-in and requires a positive byte budget. See the [dataset manifest](datasets/manifests/2026-06-30-opinion-clusters.metadata.json) and [limitations](docs/limitations.md).

## Run locally

Requirements: Node.js with pnpm, Python 3.12+, and uv.

Copy `.env.example` to `.env` before starting PostgreSQL and Redis. Generate a random hexadecimal password with `openssl rand -hex 32` and set it as `POSTGRES_PASSWORD`; `DATABASE_URL` uses that value automatically. Keep `.env` private. A CourtListener API token is optional for local citation extraction and needed only for upstream provider operations when required.

```bash
cp .env.example .env
docker compose up -d db redis
uv sync --group dev
uv run alembic upgrade head
uv run uvicorn services.api.main:app --reload --port 8000
```

In a second terminal:

```bash
pnpm install
pnpm dev
```

Open [http://localhost:3000](http://localhost:3000). Next selects the next free port if 3000 is already occupied. FastAPI docs are at [http://localhost:8000/docs](http://localhost:8000/docs). With external lookup disabled or unavailable, citation extraction remains available and the UI does not infer a case match.

Docker Compose starts the web app, API, PostgreSQL, Redis, Celery worker, and scheduler. Configure the environment file first:

```bash
cp .env.example .env
# Set POSTGRES_PASSWORD in .env to a random hexadecimal value first.
docker compose up --build --detach
```

Open [http://localhost:13010](http://localhost:13010). The API is at [http://localhost:18000](http://localhost:18000), with interactive documentation at [http://localhost:18000/docs](http://localhost:18000/docs).

## Screenshots

Responsive workbench layouts are shown below at desktop, tablet, and mobile sizes. The Playwright smoke suite checks for horizontal overflow at these viewport sizes and verifies theme and provider-error behavior.

| 1440px desktop | 768px tablet |
| --- | --- |
| ![Precedent desktop workbench at 1440px](docs/screenshots/workbench-1440.png) | ![Precedent tablet workbench at 768px](docs/screenshots/workbench-768.png) |

[390px mobile screenshot](docs/screenshots/workbench-390.png) · [1920px desktop screenshot](docs/screenshots/workbench-1920.png)

## Data and methodology

CourtListener is the primary upstream source. The application uses REST v4 citation lookup, never sends the provider credential to the browser, and represents multi-cluster results as ambiguous. No opinion text dump is downloaded. See [data sources](docs/data-sources.md), [citation resolution](docs/citation-resolution.md), and [treatment methodology](docs/treatment-methodology.md).

No claim of legal validity, “good law,” benchmark accuracy, or expert-verified annotation is made. Lexical treatment rules are versioned signals requiring source and proposition review. A citation frequency or semantic similarity score is not used as legal authority.

## Architecture

```mermaid
flowchart TD
  Brief[Researcher input] --> UI[Next.js workbench]
  UI --> API[FastAPI]
  API --> Parser[Eyecite extraction]
  API --> CL[Optional CourtListener lookup]
  API --> PG[(PostgreSQL)]
  API --> Redis[(Redis queue)]
  Redis --> Worker[Celery worker]
  Worker --> CL
  Worker --> PG
  Parser --> PG
  CL --> API
```

See [architecture](docs/architecture.md), [deployment](docs/deployment.md), [API](docs/api.md), [coverage](docs/data-coverage.md), and [security](docs/security.md).

## Development and evaluation

```bash
uv run pytest
uv run ruff check precedent services tests
pnpm typecheck
pnpm lint
pnpm build
```

Tests use compact constructed language examples and mocked/local API checks. There is no real-opinion gold dataset or evaluation score. See [known limitations](docs/limitations.md) before using this for research.

## Attribution and license

This independent project uses the CourtListener API when configured. It is not affiliated with or endorsed by CourtListener or Free Law Project. Provider terms, access limits, and applicable source-level rights must be reviewed for the intended deployment. See [LICENSE](LICENSE).
