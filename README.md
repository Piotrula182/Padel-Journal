# Padel-Journal

Dziennik padla: użytkownik zapisuje mecze i treningi, wgrywa nagrania (~30 min, 2–10 GB), a zewnętrzna usługa analizy wycina highlighty i liczy statystyki.

## Start

```bash
nvm use            # Node 22
corepack enable    # pnpm z wersji w package.json
pnpm install
cp .env.example .env   # uzupełnij DATABASE_URL, R2_*, ANALYSIS_*
pnpm db:migrate
pnpm dev               # http://localhost:3000
```

## Struktura

| Ścieżka             | Co tam jest                                                              |
| ------------------- | ------------------------------------------------------------------------ |
| `apps/web`          | Next.js: UI, API, webhooki                                               |
| `packages/db`       | Schemat Drizzle i migracje Postgres                                      |
| `packages/storage`  | Klient Cloudflare R2: multipart upload, presigned URLs                   |
| `packages/analysis` | Kontrakt `AnalysisProvider` z zewnętrzną usługą analizy + adapter `mock` |
| `docs/`             | Architektura i decyzje (ADR)                                             |

Szczegóły: [docs/architecture.md](docs/architecture.md). Konwencje pracy (także dla Claude Code): [CLAUDE.md](CLAUDE.md).

## Komendy

`pnpm dev` · `pnpm build` · `pnpm typecheck` · `pnpm lint` · `pnpm format` · `pnpm test` · `pnpm db:generate` · `pnpm db:migrate`
