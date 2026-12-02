# 0003. Nagrania: tymczasowe logowanie dev i joby w BackgroundTasks

Data: 2026-12-02 · Status: zaakceptowane (tymczasowe)

## Kontekst

Zakładka nagrań (upload, odtwarzanie, notatki, wynik analizy) potrzebuje zalogowanego użytkownika
(reguła `user_id`) i jobów (wysłanie do analizy, import wyniku). Nie ma jeszcze ani modułu logowania,
ani kolejki jobów na Postgresie.

## Decyzja

- `padel_api.auth.get_current_user` / `CurrentUser`: gdy ustawione `DEV_USER_EMAIL`, każde żądanie działa jako
  ten użytkownik (get-or-create), bez tej zmiennej API zwraca 401. Wspólny stub dla wszystkich funkcji.
  Moduł logowania podmieni tylko ciało tej zależności.
- Joby (`padel_api.jobs.analysis`) to zwykłe, idempotentne funkcje z własną sesją. Do czasu kolejki
  uruchamiamy je przez FastAPI `BackgroundTasks` (w procesie API, po wysłaniu odpowiedzi).
- Notatki w osobnej tabeli `video_notes` z opcjonalnym `position_ms` (notatka do momentu w filmie)
  i własnym `user_id`.
- Limit miejsca liczymy z nagrań `uploading` + `uploaded`; po uploadzie sprawdzamy rzeczywisty rozmiar (HEAD).
  Usunięcie nagrania kasuje obiekty w R2 i rekord (z notatkami i analizą), więc od razu zwalnia limit.

## Konsekwencje

- `DEV_USER_EMAIL` na produkcji = wszyscy są jednym użytkownikiem. Przed publicznym wdrożeniem musi być logowanie.
- Restart API w trakcie joba gubi go (brak ponowień). Kolejka na Postgresie doda ponawianie i odpytywanie
  zawieszonych jobów; funkcje jobów zostają bez zmian.
- Porzucone uploady zajmują limit, dopóki użytkownik ich nie usunie. Do zrobienia: reguła lifecycle w R2
  (abort incomplete multipart po 1 dniu) i job sprzątający rekordy `uploading` starsze niż 1 dzień.
