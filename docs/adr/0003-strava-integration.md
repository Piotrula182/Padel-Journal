# 0003. Integracja ze Stravą: import gier padla do własnej bazy

Data: 2026-12-02 · Status: proponowane

## Kontekst

Użytkownik chce dashboard gier padla ze Stravy: liczba gier, historia, kalorie, czas gry, widok miesięczny.
Ograniczenia API Stravy (stan na 2026-12):

- Limity na całą aplikację (wszyscy użytkownicy razem): odczyt 100 zapytań / 15 min i 1000 / dzień
  (po podniesieniu 200 / 2000). Nowa aplikacja działa w trybie jednego zawodnika; do 10 po zmianie
  w ustawieniach, powyżej wymaga przeglądu przez Stravę.
- Lista aktywności (`GET /athlete/activities`) nie zawiera kalorii; są tylko w szczegółach
  (`GET /activities/{id}`), czyli jedno zapytanie na grę.
- Access token żyje 6 h (odświeżanie refresh tokenem). Webhooki są wymagane, żeby wiedzieć o odwołaniu dostępu.
- Webhooki Stravy nie są podpisane.
- Umowa API: danych zawodnika nie wolno pokazywać innym użytkownikom.

## Decyzja

- OAuth (`read,activity:read_all`), `state` podpisany HMAC i powiązany z zalogowanym użytkownikiem.
- Tokeny w `strava_connections`, szyfrowane Fernetem (`STRAVA_TOKEN_KEY`).
- Importujemy tylko `sport_type == "Padel"` do `strava_activities` (unikalne `strava_id`, upsert),
  dashboard liczymy z naszej bazy, nie z API Stravy przy każdym wejściu.
- Import przyrostowy od `synced_until`; szczegóły (kalorie) najwyżej 20 na synchronizację, reszta później.
  429 przerywa pracę bez błędu, a synchronizacja ręczna ma 2 min przerwy na użytkownika.
- Webhook: walidacja Pydantic, sprawdzenie `subscription_id`, zapis do `webhook_events`, 200.
  Przetwarzanie nie ufa treści zdarzenia: stan aktywności i odwołanie dostępu sprawdza w API Stravy,
  więc podrobione zdarzenie nie usunie danych.
- Do czasu kolejki jobów zaległe zdarzenia przetwarza `POST /strava/sync` (`process_pending_events`).
- Rozłączenie lub odwołanie dostępu usuwa połączenie i wszystkie zaimportowane gry.

## Konsekwencje

- Dashboard działa bez zapytań do Stravy, więc limity zużywa tylko import.
- Bez kolejki jobów zmiany z webhooków pojawiają się dopiero przy synchronizacji; po dodaniu kolejki
  `process_pending_events` stanie się jobem.
- Przy większej liczbie użytkowników trzeba poprosić Stravę o przegląd aplikacji i wyższe limity.
- Gry zapisane w Stravie jako inny sport (np. Tennis, Workout) nie są importowane.
