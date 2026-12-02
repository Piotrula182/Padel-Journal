# Architektura

Dwie aplikacje: backend `apps/api` (FastAPI) i frontend `apps/web` (Next.js, tylko UI).
Pełna wersja z uzasadnieniami: dokument „Padel Journal — architektura” (Claude Docs).

## Hosting (jak najtaniej)

| Element  | Usługa                                                                           | Koszt na start         |
| -------- | -------------------------------------------------------------------------------- | ---------------------- |
| Frontend | Vercel (plan Hobby)                                                              | 0                      |
| API      | Render free (usypia po bezczynności) albo mały VPS (np. Hetzner, ~4–5 EUR/mies.) | 0 lub ~5 EUR           |
| Baza     | Neon free                                                                        | 0                      |
| Wideo    | Cloudflare R2 (10 GB gratis, bez opłat za transfer)                              | 0, potem ~0,015 USD/GB |

## Upload wideo

Przeglądarka wysyła plik bezpośrednio do R2 (multipart, części po 64 MB, presigned PUT).
API tylko podpisuje URL-e i zapisuje metadane w tabeli `videos`.

1. `POST /videos/uploads` → walidacja (typ `video/*`, max 10 GB, limit miejsca użytkownika), rekord `videos`
   (`uploading`), `R2Storage.start_multipart_upload()` → `upload_id` + URL-e części.
2. Przeglądarka wysyła części równolegle (np. Uppy + AWS S3 multipart), zbiera ETagi.
3. `POST /videos/{id}/complete` → `complete_multipart_upload()`, status `uploaded`, job analizy.

Odtwarzanie: `presign_get(key)` (~1 h). Bucket wymaga reguły CORS dla domeny frontendu
(PUT, GET; `ETag` w `ExposeHeaders`). Koszty przy wielu darmowych użytkownikach: limit miejsca na konto
i usuwanie oryginałów po analizie (zostają highlighty).

## Analiza (zewnętrzna usługa)

`analysis_jobs.status`: `queued → submitted → processing → completed | failed | canceled`.

1. Po uploadzie job tworzy `analysis_jobs`, woła `provider.submit(SubmitInput(video_url=presign_get(...), callback_url=...))`.
2. Usługa woła `POST /webhooks/analysis/{provider}` → `verify_webhook` → zapis `webhook_events`
   (unikalne `provider + event_id`) → 200 → job.
3. Job „import wyników”: `fetch_result()` → walidacja Pydantic → `highlights`, `match_stats` → `completed`.
4. Fallback: cykliczny job odpytuje `get_status()` dla zawieszonych jobów.

## Wyniki i składy

Gracze bez kont (`players`, prywatna lista użytkownika), mecze (`matches` + `match_players` z drużyną
i stroną kortu), turnieje americano (`tournaments`). Statystyki (`/stats/player`, `/stats/pairs`,
`/stats/leaderboard`, tabela w `/tournaments/{id}`) to deterministyczne zliczenia z liczbą meczów,
95% przedziałem Wilsona i flagą małej próby. Szczegóły: ADR 0003.

## Strava

Import gier padla ze Stravy (OAuth, `strava_connections` + `strava_activities`), dashboard liczony z naszej bazy.
Szczegóły i ograniczenia API: `docs/adr/0004-strava-integration.md`, konfiguracja: `docs/strava-setup.md`.

## Status

Zrobione: modele i migracje, klient R2, kontrakt analizy z adapterem `mock`, webhook, CI,
zakładka nagrań (`/videos`: upload multipart, lista, odtwarzanie, highlighty i statystyki z analizy,
notatki do momentów w filmie, limit miejsca). Tymczasowe logowanie dev i joby w BackgroundTasks: ADR 0003.
Następne: logowanie, kolejka jobów na Postgresie, CRUD dziennika, sprzątanie porzuconych uploadów.
