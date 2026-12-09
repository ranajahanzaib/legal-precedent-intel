# Contributing

Contributions that improve citation accuracy, evidence traceability, accessibility, security, or documentation are welcome. For legal-analysis changes, include the source passage, expected behavior, and limits of the proposed rule. Do not submit private briefs, credentials, or copyrighted source material without permission.

## Development setup

1. Fork and clone the repository:

   ```bash
   git clone https://github.com/ranajahanzaib/legal-precedent-intel.git
   cd legal-precedent-intel
   ```

2. Copy `.env.example` to `.env`. Generate a random hexadecimal password with `openssl rand -hex 32` and set it as `POSTGRES_PASSWORD`; `DATABASE_URL` uses that value automatically. Set `COURTLISTENER_API_TOKEN` only when provider access is needed and permitted.

3. Install dependencies and start the local services:

   ```bash
   uv sync --group dev
   pnpm install --frozen-lockfile
   docker compose up -d db redis
   uv run alembic upgrade head
   ```

4. Start the API and web app in separate terminals:

   ```bash
   uv run uvicorn services.api.main:app --reload --port 8000
   ```

   ```bash
   pnpm dev
   ```

## Checks

Run the relevant checks before opening a pull request:

```bash
uv run ruff check precedent services tests
uv run pyright precedent services
uv run pytest
pnpm typecheck
pnpm lint
pnpm build
pnpm test:e2e
```

Tests must use fixtures or mocked provider responses. Do not call CourtListener or download bulk data in CI. Keep test fixtures clearly identified; do not present constructed text as judicial authority.

## Pull requests

Describe the user-visible change, implementation limits, and verification performed. Link related issues and note any migration or configuration changes. Pull requests that affect legal treatment should explain attribution, negation, scope, and abstention behavior.

Report defects or request changes through the repository's GitHub issue tracker. Follow the [security policy](.github/SECURITY.md) for vulnerabilities and do not include sensitive material in public reports.
