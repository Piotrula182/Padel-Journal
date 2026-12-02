# Padel-Journal

Dziennik padla: użytkownik zapisuje mecze i treningi, wgrywa nagrania (~30 min, 2–10 GB), a zewnętrzna usługa analizy wycina highlighty i liczy statystyki.

## Start

Wymagania: Python 3.13 + [uv](https://docs.astral.sh/uv/), Node 22 + pnpm (`corepack enable`), Postgres (lokalnie lub darmowy Neon).

```bash
make install                         # uv sync + pnpm install
cp apps/api/.env.example apps/api/.env   # uzupełnij DATABASE_URL, R2_*, ANALYSIS_*
cp apps/web/.env.example apps/web/.env.local
make migrate                         # alembic upgrade head
make dev-api                         # http://localhost:8000 (docs: /docs)
make dev-web                         # http://localhost:3000
```

## Struktura

| Ścieżka    | Co tam jest                                                           |
| ---------- | --------------------------------------------------------------------- |
| `apps/api` | Backend: FastAPI, SQLAlchemy + Alembic, R2, adapter analizy, webhooki |
| `apps/web` | Frontend: Next.js (tylko UI), woła API                                |
| `docs/`    | Architektura i decyzje (ADR)                                          |

Szczegóły: [docs/architecture.md](docs/architecture.md). Konwencje pracy (także dla Claude Code): [CLAUDE.md](CLAUDE.md).

## Komendy

`make check` (lint + typecheck + testy) · `make test` · `make lint` · `make migrate` · `make dev-api` · `make dev-web`
