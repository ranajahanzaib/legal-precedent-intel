# Precedent

**Know the authority behind every argument.** Precedent is an evidence-first citation research workspace. It extracts reporter citations, attempts resolution through CourtListener, preserves ambiguous candidates for human review, and exports a review inventory.

> This platform identifies judicial treatment within available sources. Findings may be incomplete and require independent legal verification.

## Current implementation

This repository currently provides a local web workbench, a FastAPI service, Eyecite-based extraction, an optional CourtListener citation lookup adapter, conservative treatment signal rules, per-occurrence citation review, and JSON export. Audit text is not stored by the service. See [limitations](docs/limitations.md) for the substantial system components that remain unimplemented. The requested Ninth Circuit corpus is **not ingested**; no counts or treatment statistics are claimed. The 2026-06-30 cluster object was metadata-verified at 2,457,231,057 bytes; its contents and schema remain unverified. See the [dataset manifest](datasets/manifests/2026-06-30-opinion-clusters.metadata.json).

## Run locally

Requirements: Node.js with pnpm, Python 3.12+, and uv.

```bash
cp .env.example .env
# Add a CourtListener token to .env for external lookup if your use is permitted.
uv sync --group dev
uv run uvicorn services.api.main:app --reload --port 8000
```

In a second terminal:

```bash
pnpm install
pnpm dev
```

Open [http://localhost:3000](http://localhost:3000). Next selects the next free port if 3000 is already occupied. FastAPI docs are at [http://localhost:8000/docs](http://localhost:8000/docs). With external lookup disabled or unavailable, citation extraction remains available and the UI does not infer a case match.

Docker Compose starts the same web and API services:

```bash
cp .env.example .env
docker compose up --build
```

## Visual review

The desktop and narrow-screen layouts were captured and reviewed at 1440px, 1920px, 768px, and 390px. The smoke suite checks for horizontal overflow at each size and verifies the theme and provider-error states.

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
  API --> Parser[Eyecite citation extraction]
  API --> CL[Optional CourtListener citation lookup]
  API --> Rules[Conservative treatment rules]
  Parser --> UI
  CL --> UI
  Rules --> UI
```

See [architecture](docs/architecture.md), [deployment](docs/deployment.md), [API](docs/api.md), and [coverage](docs/data-coverage.md).

## Development and evaluation

```bash
uv run pytest
uv run ruff check precedent services tests
pnpm typecheck
pnpm lint
pnpm build
```

Tests use compact constructed language examples and mocked/local API checks. There is no real-opinion gold dataset or evaluation score. No screenshot review across the requested viewport matrix is claimed yet.

## Attribution and license

This independent project uses the CourtListener API when configured. It is not affiliated with or endorsed by CourtListener or Free Law Project. Provider terms, access limits, and applicable source-level rights must be reviewed for the intended deployment. See [LICENSE](LICENSE).
