# 0002. Backend w Pythonie (FastAPI), frontend w Next.js

Data: 2026-12-02 · Status: zaakceptowane

## Kontekst

Piotr woli pracować w Pythonie. Aplikacja ma obsługiwać wielu użytkowników za darmo, przy minimalnych kosztach.
Szkielet z ADR 0001 był w całości w TypeScripcie.

## Decyzja

- `apps/api`: FastAPI + SQLAlchemy 2 + Alembic + Pydantic, zarządzany przez uv.
- `apps/web`: Next.js wyłącznie jako UI; komunikacja z API przez HTTP, typy z OpenAPI.
- Moduły domenowe (storage R2, adapter analizy, model danych) przeniesione 1:1 z wersji TS do Pythona.
- Kolejka jobów na Postgresie (bez Redisa), wybór biblioteki przy implementacji jobów.

## Konsekwencje

- Logika i dane w jednym języku, który Piotr zna; frontend nadal w React/Next.js.
- Dwa wdrożenia (API i frontend) i CORS między domenami.
- Darmowe progi (Vercel, Neon, R2) + darmowy lub tani hosting API.
