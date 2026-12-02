"use client";

import { type FormEvent, useState } from "react";
import { api } from "@/lib/api";
import type { Player } from "./types";
import { errorMessage } from "./useApi";

export function PlayersPanel({ players, onChange }: { players: Player[]; onChange: () => void }) {
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function add(e: FormEvent) {
    e.preventDefault();
    try {
      await api("/players", { method: "POST", body: JSON.stringify({ name }) });
      setName("");
      setError(null);
      onChange();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function remove(id: string) {
    try {
      await api(`/players/${id}`, { method: "DELETE" });
      onChange();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <section className="space-y-3">
      <p className="text-sm text-neutral-600">
        Gracze nie muszą mieć konta. To Twoja prywatna lista osób, z którymi i przeciwko którym grasz.
      </p>
      <form onSubmit={add} className="flex gap-2">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Imię lub ksywka"
          maxLength={100}
          required
          className="flex-1 rounded border px-2 py-1"
        />
        <button type="submit" className="rounded bg-neutral-900 px-3 py-1 text-white">
          Dodaj
        </button>
      </form>
      {error && <p className="text-sm text-red-600">{error}</p>}
      <ul className="divide-y rounded border bg-white">
        {players.map((p) => (
          <li key={p.id} className="flex items-center justify-between px-3 py-2">
            <span>
              {p.name} {p.is_self && <span className="text-xs text-neutral-500">(Ty)</span>}
            </span>
            {!p.is_self && (
              <button type="button" onClick={() => remove(p.id)} className="text-sm text-neutral-500">
                Usuń
              </button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
