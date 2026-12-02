# 0005. Wyniki meczów i statystyki składów: tylko deterministyczne zliczenia

Data: 2026-12-02 · Status: zaproponowane

## Kontekst

Piotr chce zbierać wyniki meczów i turniejów americano i analizować składy (kto z kim, na której
stronie, przeciwko komu). Warunek: 100% oparcia na danych, zero zgadywania i halucynacji.
Gracze często nie mają kont w aplikacji. Logowania jeszcze nie ma.

## Decyzja

- **Gracze (`players`) to prywatna lista użytkownika**, bez kont. Każdy użytkownik ma jednego gracza
  `is_self` (tworzony automatycznie), który jest domyślnym obiektem statystyk. Łączenie gracza z kontem
  innego użytkownika zostawiamy na później.
- **Mecz (`matches`)** ma 4 graczy (`match_players`: drużyna A/B, strona lewa/prawa lub nieznana) i wynik
  w jednym z dwóch trybów: `sets` (sety i gemy) albo `points` (punkty americano/mexicano). Opcjonalnie
  należy do turnieju (`tournaments`) z numerem rundy. Znana strona jednego gracza wyznacza stronę partnera.
- **Zwycięzca nie jest zapisywany, tylko liczony z wyniku** (więcej setów / punktów; równo = remis).
- **Statystyki to wyłącznie zliczenia** w czystym module `results/stats.py`: bilans W–R–P, odsetek wygranych,
  gemy/punkty. Przy każdej liczbie podajemy liczbę meczów, 95% przedział Wilsona i flagę `low_sample`
  (poniżej 10 meczów). Żadnego LLM, modeli predykcyjnych ani generowanych wniosków.
- Tabela turnieju: suma punktów, potem bilans punktów, wygrane, bilans gemów.
- Idempotencja: klient może podać `id` meczu/turnieju; powtórzony POST zwraca istniejący rekord.
- Do czasu modułu logowania `padel_api.auth.get_current_user` jest stubem (401, lokalnie `DEV_USER_EMAIL`).

## Konsekwencje

- Wyniki są tak dobre jak wpisane dane; aplikacja niczego nie dopowiada. Pytanie „dlaczego” zostaje
  przy użytkowniku: dostaje rozbicie (strona, partner, rywale), a nie interpretację.
- Przedział Wilsona uczciwie pokazuje, że 3 wygrane na 3 mecze to jeszcze nie reguła.
- Statystyki liczone w Pythonie z wszystkich meczów użytkownika na żądanie; przy setkach meczów to
  milisekundy. Gdyby urosło do tysięcy, można dodać cache albo agregaty w SQL.
