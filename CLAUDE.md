# Padel Journal

Dziennik padla: użytkownik zapisuje mecze i treningi, wgrywa nagrania (~30 min, 2–10 GB),
a zewnętrzna usługa analizy wycina highlighty i liczy statystyki.
**Samej analizy wideo NIE budujemy w tym repo.** Integrujemy się z nią przez adapter
(`apps/api/src/padel_api/analysis`). Usługa jeszcze niewybrana (prawdopodobnie aplikacja znajomego),
więc pracujemy na adapterze `mock`.

Aplikacja dla wielu użytkowników, darmowa (bez płatności). Priorytet: jak najniższe koszty utrzymania.
Architektura i decyzje: `docs/architecture.md`, `docs/adr/`.

## Stack

- **Backend `apps/api`**: Python 3.13, FastAPI, SQLAlchemy 2 (sync) + Alembic, Pydantic v2 / pydantic-settings,
  boto3 (Cloudflare R2), Postgres (Neon). Narzędzia: uv, ruff, mypy (strict), pytest.
- **Frontend `apps/web`**: Next.js 16 (App Router), React 19, Tailwind 4, TypeScript strict, Biome. Tylko UI:
  cała logika i dostęp do bazy są w API.
- Planowane: logowanie w API (sesja w ciasteczku httpOnly), kolejka jobów na Postgresie (np. Procrastinate)
  zamiast Redisa, żeby nie płacić za dodatkową usługę.

## Struktura

```
apps/api/src/padel_api/
  main.py            fabryka aplikacji (create_app), rejestracja routerów
  config.py          ustawienia z env (pydantic-settings)
  db.py              silnik i sesja SQLAlchemy (zależność get_session)
  models.py          modele SQLAlchemy = schemat bazy
  routers/           endpointy HTTP, jeden plik na obszar (webhooks, journal, videos, ...)
  storage/           klient R2: multipart, presign, delete; układ kluczy (keys.py)
  analysis/          port AnalysisProvider, schematy wyniku, adaptery (providers/)
apps/api/migrations/ migracje Alembic
apps/api/tests/      pytest (SQLite w pamięci; CI dodatkowo sprawdza migracje na Postgresie)
apps/web/src/app/       routing Next.js
apps/web/src/features/  UI per funkcja (journal, videos, stats)
apps/web/src/lib/api.ts klient API; typy generowane z OpenAPI do src/lib/api-types.ts
```

Moduły `storage` i `analysis` nie importują FastAPI. Routery są cienkie: walidacja, autoryzacja,
wywołanie logiki, odpowiedź.

## Komendy

```
make install     # uv sync + pnpm install
make dev-api     # uvicorn z --reload, http://localhost:8000/docs
make dev-web     # next dev, http://localhost:3000
make check       # ruff + mypy + pytest + biome + tsc
make test        # tylko pytest
make migrate     # alembic upgrade head
cd apps/api && uv run alembic revision --autogenerate -m "opis"   # nowa migracja
pnpm --filter @padel/web api:types                                 # typy TS z OpenAPI (API musi działać)
```

Po zmianie kodu uruchom testy i linty tylko dotkniętej części (`cd apps/api && uv run pytest tests/test_x.py`),
pełne `make check` przed PR.

## Reguły, których nie łamiemy

1. **Wideo nigdy nie przechodzi przez serwer aplikacji.** Upload: przeglądarka → R2 przez
   presigned URL (multipart). Odtwarzanie: krótko żyjący presigned GET. API tylko podpisuje linki
   i zapisuje metadane.
2. **Zewnętrzna analiza tylko przez `AnalysisProvider`.** Żadnego kodu konkretnej usługi poza
   `analysis/providers/`. Wynik zawsze mapowany na nasz schemat Pydantic (`analysis/schemas.py`).
3. **Webhooki: zweryfikuj podpis, zapisz zdarzenie (`webhook_events`, idempotentnie), odpowiedz 200,
   resztę zrób w jobie.** Żadnej ciężkiej logiki w handlerze.
4. **Każdy job i handler jest idempotentny.** Powtórzone wywołanie nie dubluje danych
   (pomagają unikalne ograniczenia w modelach).
5. **Każde wejście z zewnątrz (body, query, webhook, env) walidujemy Pydantikiem.**
6. **Każde zapytanie o dane użytkownika filtruje po `user_id`** zalogowanego użytkownika.
7. **Limity kosztów**: każdy upload sprawdza `users.storage_quota_bytes`; nie dodajemy płatnych usług
   bez decyzji Piotra.
8. **Zmiany schematu tylko przez migracje Alembic**, nigdy ręcznie na bazie i nigdy przez edycję
   zastosowanej migracji. Przejrzyj wygenerowaną migrację (autogenerate nie usuwa typów ENUM w downgrade).
9. Sekrety tylko w `.env` (nie commitujemy), lista zmiennych w `.env.example` danej aplikacji.

## Konwencje kodu

- Nazwy w kodzie, commity, PR-y: po angielsku. Komentarze, komunikacja z Piotrem i teksty UI: po polsku.
- Python: pełne type hints (mypy strict), `Annotated[..., Depends(...)]` w endpointach, Pydantic do
  wejścia/wyjścia API (schematy odpowiedzi osobno od modeli SQLAlchemy).
- TypeScript: Server Components domyślnie, `"use client"` tylko gdy potrzebny stan; brak `any`.
- Pliki Pythona `snake_case.py`, komponenty React `PascalCase.tsx`.
- Nowa funkcja = router + schematy w API, folder w `apps/web/src/features/`, testy.
- Większa decyzja architektoniczna = krótki ADR w `docs/adr/NNNN-tytul.md`.

## Workflow z Claude

- Przed większą zmianą: krótki plan (pliki, kroki), potem implementacja.
- Jeden branch i jeden PR na funkcję; Conventional Commits (`feat:`, `fix:`, `chore:`, ...).
- Przed PR: `make check`, potem `/code-review`. Zmiany w auth, uploadzie lub webhookach: dodatkowo
  `/security-review`.
- Skille projektu: `padel-feature` (nowa funkcja), `padel-db-migration` (zmiana schematu),
  `padel-analysis-adapter` (adapter usługi analizy).
- Gdy coś jest niejasne (np. format danych od usługi analizy), zapytaj zamiast zgadywać.
