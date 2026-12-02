"use client";

import { type FormEvent, useState } from "react";
import { api } from "@/lib/api";
import { RecordCells, RecordHeaders } from "./RecordCells";
import type { Tournament, TournamentDetail, TournamentIn } from "./types";
import { errorMessage, useApi } from "./useApi";

const FORMAT_LABEL: Record<Tournament["format"], string> = {
  americano: "americano",
  mexicano: "mexicano",
  other: "inny",
};

export function TournamentsPanel({
  tournaments,
  onChange,
}: {
  tournaments: Tournament[];
  onChange: () => void;
}) {
  const [name, setName] = useState("");
  const [format, setFormat] = useState<Tournament["format"]>("americano");
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [error, setError] = useState<string | null>(null);
  const [clientId, setClientId] = useState(() => crypto.randomUUID());
  const [openId, setOpenId] = useState<string | null>(null);
  const detail = useApi<TournamentDetail>(openId ? `/tournaments/${openId}` : null);

  async function add(e: FormEvent) {
    e.preventDefault();
    const body: TournamentIn = {
      id: clientId,
      name,
      format,
      played_at: new Date(`${date}T12:00:00`).toISOString(),
    };
    try {
      await api("/tournaments", { method: "POST", body: JSON.stringify(body) });
      setName("");
      setError(null);
      setClientId(crypto.randomUUID());
      onChange();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const input = "rounded border px-2 py-1";
  return (
    <section className="space-y-4">
      <form onSubmit={add} className="flex flex-wrap gap-2">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Nazwa, np. Czwartkowe americano"
          required
          maxLength={200}
          className={`flex-1 ${input}`}
        />
        <select
          value={format}
          onChange={(e) => setFormat(e.target.value as Tournament["format"])}
          className={input}
        >
          {Object.entries(FORMAT_LABEL).map(([v, l]) => (
            <option key={v} value={v}>
              {l}
            </option>
          ))}
        </select>
        <input
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          required
          className={input}
        />
        <button type="submit" className="rounded bg-neutral-900 px-3 py-1 text-white">
          Dodaj turniej
        </button>
      </form>
      <p className="text-xs text-neutral-500">
        Mecze turnieju dodajesz w zakładce „Mecze”, wybierając turniej.
      </p>
      {error && <p className="text-sm text-red-600">{error}</p>}
      <ul className="divide-y rounded border bg-white">
        {tournaments.map((t) => (
          <li key={t.id} className="px-3 py-2">
            <button
              type="button"
              onClick={() => setOpenId(openId === t.id ? null : t.id)}
              className="flex w-full justify-between text-left"
            >
              <span className="font-medium">{t.name}</span>
              <span className="text-sm text-neutral-500">
                {FORMAT_LABEL[t.format]} · {new Date(t.played_at).toLocaleDateString("pl-PL")}
              </span>
            </button>
            {openId === t.id && detail.data && (
              <div className="mt-2 overflow-x-auto">
                <p className="mb-1 text-sm text-neutral-500">
                  Tabela: suma punktów, potem bilans. {detail.data.matches.length} meczów.
                </p>
                <table className="w-full text-sm">
                  <thead className="bg-neutral-100 text-neutral-600">
                    <tr>
                      <th className="px-2 py-1 text-left">#</th>
                      <th className="px-2 py-1 text-left">Gracz</th>
                      <RecordHeaders />
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {detail.data.standings.map((s, i) => (
                      <tr key={s.player.player_id}>
                        <td className="px-2 py-1">{i + 1}</td>
                        <td className="px-2 py-1">{s.player.name}</td>
                        <RecordCells record={s.record} />
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
