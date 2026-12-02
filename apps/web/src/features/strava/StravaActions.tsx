"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import type { SyncResult } from "./types";

const ERRORS: Record<string, string> = {
  sync_cooldown: "Synchronizacja była przed chwilą. Spróbuj za 2 minuty.",
  strava_rate_limited: "Strava chwilowo ogranicza liczbę zapytań. Spróbuj za kwadrans.",
  strava_reauth_required: "Dostęp do Stravy wygasł albo został odwołany. Połącz konto ponownie.",
  strava_not_configured: "Integracja ze Stravą nie jest jeszcze skonfigurowana na serwerze.",
};

function errorMessage(err: unknown): string {
  if (err instanceof ApiError && typeof err.detail === "object" && err.detail !== null) {
    const detail = (err.detail as { detail?: unknown }).detail;
    if (typeof detail === "string" && detail in ERRORS) return ERRORS[detail] ?? detail;
  }
  return "Coś poszło nie tak. Spróbuj ponownie.";
}

/** Przycisk "Połącz ze Stravą": API zwraca adres zgody w Stravie, przechodzimy na niego. */
export function ConnectButton() {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function connect() {
    setBusy(true);
    try {
      const { authorize_url } = await api<{ authorize_url: string }>("/strava/connect", { method: "POST" });
      window.location.assign(authorize_url);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }
  return (
    <div>
      <button
        type="button"
        onClick={connect}
        disabled={busy}
        className="btn bg-strava text-white hover:brightness-110"
      >
        Połącz ze Stravą
      </button>
      {error ? <p className="mt-2 text-sm text-danger">{error}</p> : null}
    </div>
  );
}

/** Synchronizacja gier; `autoStart` uruchamia ją od razu po połączeniu konta. */
export function SyncButton({ autoStart = false }: { autoStart?: boolean }) {
  const router = useRouter();
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const started = useRef(false);

  async function sync() {
    setBusy(true);
    setMessage(null);
    try {
      const r = await api<SyncResult>("/strava/sync", { method: "POST" });
      const parts = [`Nowe gry: ${r.imported}.`];
      if (r.details_pending > 0) {
        parts.push(`Kalorie dla ${r.details_pending} gier dociągniemy przy kolejnej synchronizacji.`);
      }
      if (r.rate_limited) parts.push("Strava ograniczyła liczbę zapytań, resztę pobierzemy później.");
      setMessage(parts.join(" "));
      router.refresh();
    } catch (err) {
      setMessage(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (autoStart && !started.current) {
      started.current = true;
      void sync();
    }
  });

  return (
    <div className="flex flex-col items-end gap-1">
      <button type="button" onClick={sync} disabled={busy} className="btn btn-secondary">
        {busy ? "Synchronizuję…" : "Synchronizuj"}
      </button>
      {message ? <p className="max-w-xs text-right text-xs text-muted">{message}</p> : null}
    </div>
  );
}

export function DisconnectButton() {
  const router = useRouter();
  const [confirming, setConfirming] = useState(false);
  async function disconnect() {
    await api<null>("/strava/connection", { method: "DELETE" }).catch(() => null);
    router.refresh();
  }
  if (!confirming) {
    return (
      <button type="button" onClick={() => setConfirming(true)} className="text-sm text-muted underline">
        Odłącz Stravę
      </button>
    );
  }
  return (
    <span className="text-sm text-muted">
      Usunąć połączenie i zaimportowane gry?{" "}
      <button type="button" onClick={disconnect} className="font-medium text-danger underline">
        Tak, odłącz
      </button>{" "}
      <button type="button" onClick={() => setConfirming(false)} className="underline">
        Anuluj
      </button>
    </span>
  );
}
