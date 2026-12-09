.PHONY: install api web test lint typecheck build

install:
	uv sync --group dev
	pnpm install

api:
	uv run uvicorn services.api.main:app --reload --port 8000

web:
	pnpm dev

test:
	uv run pytest

lint:
	uv run ruff check precedent services tests
	pnpm lint

typecheck:
	pnpm typecheck

build:
	pnpm build
