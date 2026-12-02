"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";

/** Pobiera dane z API po stronie klienta (sesja w ciasteczku) i pozwala je odświeżyć. */
export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  // Nowa ścieżka (inny gracz/turniej): nie pokazuj starych liczb pod nowym wyborem.
  // biome-ignore lint/correctness/useExhaustiveDependencies: celowo reaguje tylko na zmianę path
  useEffect(() => {
    setData(null);
    setError(null);
  }, [path]);

  useEffect(() => {
    if (path === null) return;
    let active = true;
    // version wymusza ponowne pobranie po reload()
    void version;
    api<T>(path)
      .then((d) => {
        if (active) {
          setData(d);
          setError(null);
        }
      })
      .catch((e: unknown) => {
        if (active) setError(errorMessage(e));
      });
    return () => {
      active = false;
    };
  }, [path, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return { data, error, reload, version };
}

const MESSAGES: Record<string, string> = {
  not_authenticated: "Zaloguj się, żeby zobaczyć swoje wyniki.",
  player_name_taken: "Gracz o tej nazwie już istnieje.",
  player_has_matches: "Gracz ma zapisane mecze, nie można go usunąć.",
  cannot_delete_self: "Nie można usunąć siebie.",
  unknown_player: "Nieznany gracz.",
  unknown_tournament: "Nieznany turniej.",
};

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    const detail = e.detail as { detail?: unknown } | null;
    if (typeof detail?.detail === "string") return MESSAGES[detail.detail] ?? detail.detail;
    if (e.status === 422) return "Sprawdź dane formularza (np. 4 różnych graczy, poprawny wynik).";
    return `Błąd API (${e.status}).`;
  }
  return "Brak połączenia z API.";
}
