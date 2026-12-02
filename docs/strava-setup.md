# Strava: konfiguracja

## 1. Aplikacja w Stravie

1. Zaloguj się na konto Strava (tworzenie aplikacji API wymaga subskrypcji Strava) i otwórz
   https://www.strava.com/settings/api.
2. Utwórz aplikację: nazwa, strona, opis, ikona. **Authorization Callback Domain** = domena API
   (lokalnie `localhost`, na produkcji np. `api.twojadomena.pl`).
3. Skopiuj **Client ID** i **Client Secret** do `apps/api/.env`:

```
STRAVA_CLIENT_ID=...
STRAVA_CLIENT_SECRET=...
STRAVA_TOKEN_KEY=...   # python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Nowa aplikacja obsługuje tylko 1 zawodnika (Twoje konto). W ustawieniach API można podnieść limit do 10,
a powyżej trzeba wysłać aplikację do przeglądu przez Stravę (formularz w ustawieniach API).

## 2. Webhooki (produkcja, API dostępne publicznie przez HTTPS)

Ustaw losowy `STRAVA_WEBHOOK_VERIFY_TOKEN`, wdroż API, potem załóż subskrypcję (jedna na aplikację):

```
curl -X POST https://www.strava.com/api/v3/push_subscriptions \
  -F client_id=$STRAVA_CLIENT_ID -F client_secret=$STRAVA_CLIENT_SECRET \
  -F callback_url=https://<domena-api>/webhooks/strava -F verify_token=$STRAVA_WEBHOOK_VERIFY_TOKEN
```

Zwrócone `id` wpisz jako `STRAVA_SUBSCRIPTION_ID` i zrestartuj API. Do tego czasu webhooki są odrzucane (403),
a dane odświeża przycisk „Synchronizuj”.

## 3. Lokalnie bez logowania

Dopóki nie ma modułu logowania, ustaw `DEV_USER_EMAIL=ty@example.com`: ten użytkownik jest „zalogowany”.
Wejdź na http://localhost:3000/strava i kliknij „Połącz ze Stravą”.

## Uwagi

- Importujemy tylko aktywności z typem sportu **Padel**. Starsze gry zapisane jako inny sport trzeba
  w Stravie zmienić na Padel, żeby się pojawiły.
- Zgodnie z umową API Stravy dane widzi wyłącznie ich właściciel. Nie pokazujemy ich innym użytkownikom.
- Na produkcji trzeba użyć oficjalnego przycisku „Connect with Strava” i logo „Powered by Strava”
  z wytycznych marki: https://developers.strava.com/guidelines/
