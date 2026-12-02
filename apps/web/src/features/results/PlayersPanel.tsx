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
      <p className="text-sm text-muted">
        Gracze nie muszą mieć konta. To Twoja prywatna lista osób, z którymi i przeciwko którym grasz.
      </p>
      <form onSubmit={add} className="flex gap-2">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Imię lub ksywka"
          maxLength={100}
          required
          className="field flex-1"
        />
        <button type="submit" className="btn btn-primary">
          Dodaj
        </button>
      </form>
      {error && <p className="text-sm text-danger">{error}</p>}
      <ul className="card divide-y divide-line">
        {players.map((p) => (
          <li key={p.id} className="flex items-center justify-between px-3 py-2">
            <span>
              {p.name} {p.is_self && <span className="text-xs text-muted">(Ty)</span>}
            </span>
            {!p.is_self && (
              <button type="button" onClick={() => remove(p.id)} className="text-sm text-muted">
                Usuń
              </button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
