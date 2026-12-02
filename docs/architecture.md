# Architektura

Pełna wersja z uzasadnieniami: dokument „Padel Journal — architektura” (Claude Docs). Tu skrót.

## Upload wideo

Przeglądarka wysyła plik bezpośrednio do R2 (multipart, części po 64 MB, presigned PUT).
Backend tylko podpisuje URL-e i zapisuje metadane w tabeli `video`.

1. `POST /api/uploads` → walidacja (typ `video/*`, max 10 GB), rekord `video` (`uploading`),
   `storage.startMultipartUpload()` → `uploadId` + URL-e części.
2. Przeglądarka wysyła części równolegle (np. Uppy + AWS S3 multipart), zbiera ETagi.
3. `POST /api/uploads/{id}/complete` → `storage.completeMultipartUpload()`, status `uploaded`,
   zdarzenie `video.uploaded` do kolejki.

Odtwarzanie: `storage.presignGet(key)` (ważny ~1 h). Bucket wymaga reguły CORS dla domeny aplikacji
(metody PUT, GET; nagłówek `ETag` w `ExposeHeaders`).

## Analiza (zewnętrzna usługa)

`analysis_job.status`: `queued → submitted → processing → completed | failed | canceled`.

1. `video.uploaded` → job tworzy `analysis_job`, woła `provider.submit({ videoUrl: presignGet(...), callbackUrl })`.
2. Usługa woła `POST /api/webhooks/analysis/{provider}` → `verifyWebhook` → zapis `webhook_event`
   (unikalne `provider + eventId`) → 200 → job.
3. Job „import wyników”: `fetchResult()` → walidacja Zod → `highlight`, `match_stats` → `completed`.
4. Fallback: cykliczny job odpytuje `getStatus()` dla zawieszonych jobów.

## Status

Zrobione: schemat bazy, klient R2, kontrakt analizy z adapterem `mock`, webhook.
Następne: auth (Better Auth), endpointy uploadu + UI, Inngest i joby analizy, CRUD dziennika.
