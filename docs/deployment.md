# Deployment

Local run: copy `.env.example` to `.env`, configure `COURTLISTENER_API_TOKEN` if external lookup is desired, then run `uv sync`, `uv run uvicorn services.api.main:app --port 8000`, and in another terminal run `pnpm install && pnpm dev`. Open `http://localhost:3000`.

Docker: `docker compose up --build`. The current compose runs only web and API, not PostgreSQL, Redis, or a worker because those services are not connected to the application yet. The web image uses standalone Next.js output. Set `NEXT_PUBLIC_API_URL` to the reachable API URL for remote browser deployments; do not put secrets in it.
