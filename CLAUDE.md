# Padel Journal

Dziennik padla: użytkownik zapisuje mecze i treningi, wgrywa nagrania (~30 min, 2–10 GB),
a zewnętrzna usługa analizy wycina highlighty i liczy statystyki.
**Samej analizy wideo NIE budujemy w tym repo.** Integrujemy się z nią przez adapter (`packages/analysis`).

Architektura i decyzje: `docs/architecture.md`, `docs/adr/`.

## Stack

- TypeScript (strict) wszędzie, Node 22, pnpm workspaces + Turborepo
- `apps/web`: Next.js 16 (App Router), React 19, Tailwind 4 (shadcn/ui gdy dojdą komponenty)
- PostgreSQL (Neon) + Drizzle ORM, migracje przez drizzle-kit
- Storage wideo: Cloudflare R2 (API S3), bucket prywatny
- Walidacja: Zod 4 · Testy: Vitest (unit), Playwright (e2e, gdy dojdzie UI) · Lint/format: Biome
- Planowane: Better Auth (`packages/auth`), Inngest do jobów w tle (`packages/jobs`)

## Struktura

```
apps/web/src/app/        routing: strony, route handlers, webhooki
apps/web/src/features/   logika UI per funkcja (journal, videos, stats)
apps/web/src/server.ts   singletony serwerowe: getDb(), getStorage(), getProvider()
apps/web/src/env.ts      walidowane zmienne środowiskowe (Zod)
packages/db/             schema Drizzle (src/schema.ts), migracje (migrations/)
packages/storage/        klient R2: multipart, presign, delete; układ kluczy (keys.ts)
packages/analysis/       port AnalysisProvider, schematy wyniku, adaptery (providers/)
```

Zasada zależności: `apps/*` importuje z `packages/*`, nigdy odwrotnie.
Pakiety nie importują niczego z Next.js. Pakiety są konsumowane jako źródła TS (bez builda),
nowy pakiet dopisz do `transpilePackages` w `apps/web/next.config.ts`.

## Komendy

```
pnpm dev            # aplikacja lokalnie
pnpm typecheck      # tsc w całym monorepo
pnpm lint           # biome check
pnpm format         # biome check --write
pnpm test           # vitest we wszystkich pakietach
pnpm --filter @padel/<pakiet> test
pnpm db:generate    # drizzle-kit generate po zmianie schema
pnpm db:migrate     # zastosuj migracje
```

Po zmianie kodu uruchom `pnpm typecheck` i testy dotkniętego pakietu, nie cały zestaw bez potrzeby.

## Reguły, których nie łamiemy

1. **Wideo nigdy nie przechodzi przez serwer aplikacji.** Upload: przeglądarka → R2 przez
   presigned URL (multipart). Odtwarzanie: krótko żyjący presigned GET. Backend tylko podpisuje linki
   i zapisuje metadane.
2. **Zewnętrzna analiza tylko przez `AnalysisProvider`.** Żadnego kodu konkretnej usługi poza
   `packages/analysis/src/providers/`. Wynik zawsze mapowany na nasz schemat Zod (`schemas.ts`).
3. **Webhooki: zweryfikuj podpis, zapisz zdarzenie (`webhook_event`, idempotentnie), odpowiedz 200,
   resztę zrób w jobie.** Żadnej ciężkiej logiki w handlerze.
4. **Każdy job i handler jest idempotentny.** Powtórzone wywołanie nie dubluje danych
   (pomagają unikalne indeksy w schemacie).
5. **Każde wejście z zewnątrz (body, query, webhook, env) walidujemy Zodem.**
6. **Każde zapytanie o dane użytkownika filtruje po `userId`** zalogowanego użytkownika.
7. **Zmiany schematu bazy tylko przez migracje drizzle-kit**, nigdy ręcznie na bazie i nigdy
   przez edycję zastosowanej migracji. Przejrzyj wygenerowany SQL przed commitem.
8. Sekrety tylko w `.env` (nie commitujemy), lista zmiennych w `.env.example`.

## Konwencje kodu

- Nazwy w kodzie, commity, PR-y: po angielsku. Komentarze, komunikacja z Piotrem i teksty UI: po polsku.
- Server Components domyślnie; `"use client"` tylko gdy potrzebny stan lub efekty.
- Mutacje: Server Actions lub route handlers z walidacją Zod i sprawdzeniem właściciela zasobu.
- Pliki `kebab-case.ts`, komponenty `PascalCase`, jeden komponent na plik.
- Brak `any`; typy z Zod (`z.infer`) i Drizzle (`$inferSelect`).
- Nowa funkcja = nowy folder w `features/` (+ ewentualnie pakiet); nie rozlewamy jej po całym repo.
- Większa decyzja architektoniczna = krótki ADR w `docs/adr/NNNN-tytul.md`.

## Workflow z Claude

- Przed większą zmianą: krótki plan (pliki, kroki), potem implementacja.
- Jeden branch i jeden PR na funkcję; Conventional Commits (`feat:`, `fix:`, `chore:`, ...).
- Przed PR: `pnpm typecheck && pnpm lint && pnpm test`, potem `/code-review`.
  Zmiany w auth, uploadzie lub webhookach: dodatkowo `/security-review`.
- Skille projektu: `padel-feature` (nowa funkcja), `padel-db-migration` (zmiana schematu),
  `padel-analysis-adapter` (adapter usługi analizy).
- Bez wybranej usługi analizy pracuj na adapterze `mock` (`ANALYSIS_PROVIDER=mock`).
- Gdy coś jest niejasne (np. format danych od usługi analizy), zapytaj zamiast zgadywać.
