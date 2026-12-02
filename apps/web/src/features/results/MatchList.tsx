"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import type { Match, Player, Team } from "./types";
import { sideLabel } from "./types";
import { errorMessage } from "./useApi";

function score(m: Match): string {
  if (m.scoring === "points") return `${m.points_a}:${m.points_b} pkt`;
  return (m.sets ?? []).map((s) => `${s.a}:${s.b}`).join(" ");
}

export function MatchList({
  matches,
  players,
  onChange,
}: {
  matches: Match[];
  players: Player[];
  onChange: () => void;
}) {
  const [error, setError] = useState<string | null>(null);
  const names = new Map(players.map((p) => [p.id, p.name]));
  const team = (m: Match, t: Team) =>
    m.players
      .filter((p) => p.team === t)
      .map((p) => `${names.get(p.player_id) ?? "?"}${p.side ? ` (${sideLabel(p.side)})` : ""}`)
      .join(" / ");

  async function remove(id: string) {
    try {
      await api(`/matches/${id}`, { method: "DELETE" });
      onChange();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  if (matches.length === 0) return <p className="text-sm text-neutral-500">Brak zapisanych meczów.</p>;
  return (
    <>
      {error && <p className="text-sm text-red-600">{error}</p>}
      <ul className="divide-y rounded border bg-white">
        {matches.map((m) => (
          <li key={m.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
            <span className="w-32 text-neutral-500">{new Date(m.played_at).toLocaleDateString("pl-PL")}</span>
            <span className={`flex-1 ${m.winner === "a" ? "font-semibold" : ""}`}>{team(m, "a")}</span>
            <span className="tabular-nums">{score(m)}</span>
            <span className={`flex-1 text-right ${m.winner === "b" ? "font-semibold" : ""}`}>
              {team(m, "b")}
            </span>
            <button type="button" onClick={() => remove(m.id)} className="text-neutral-400">
              Usuń
            </button>
          </li>
        ))}
      </ul>
    </>
  );
}
