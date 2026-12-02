# Wspólne komendy dla całego repo. Backend: apps/api (uv), frontend: apps/web (pnpm).
.PHONY: install dev-api dev-web migrate lint test typecheck check

install:
	cd apps/api && uv sync
	pnpm install

dev-api:
	cd apps/api && uv run uvicorn padel_api.main:create_app --factory --reload

dev-web:
	pnpm dev

migrate:
	cd apps/api && uv run alembic upgrade head

lint:
	cd apps/api && uv run ruff check . && uv run ruff format --check .
	pnpm lint

typecheck:
	cd apps/api && uv run mypy
	pnpm typecheck

test:
	cd apps/api && uv run pytest -q

check: lint typecheck test
