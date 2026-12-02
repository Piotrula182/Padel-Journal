# 0001. Monorepo TypeScript, Next.js, Postgres, Cloudflare R2

Data: 2026-12-02 · Status: zastąpione przez [0002](0002-python-backend.md)

## Kontekst

Aplikacja webowa z dziennikiem gry i uploadem nagrań 2–10 GB. Analizę robi zewnętrzna usługa.
Jeden programista pracujący z Claude Code; funkcje będą dochodzić.

## Decyzja

- Monorepo pnpm + Turborepo, TypeScript wszędzie.
- Next.js jako jedna aplikacja na UI i API.
- PostgreSQL + Drizzle.
- Cloudflare R2 na wideo, upload bezpośrednio z przeglądarki przez presigned URLs.
- Analiza za interfejsem `AnalysisProvider` z adapterami.

## Konsekwencje

- Brak opłat za egress przy odtwarzaniu dużych plików; serwer aplikacji nie przenosi bajtów wideo.
- Wymiana dostawcy analizy = nowy adapter, bez zmian w reszcie.
- Adaptacyjny streaming (HLS) wymaga później dołożenia Cloudflare Stream / Mux.
