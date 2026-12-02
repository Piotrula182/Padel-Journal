"use client";

import { useState } from "react";
import { MatchForm } from "./MatchForm";
import { MatchList } from "./MatchList";
import { PairsPanel } from "./PairsPanel";
import { PlayersPanel } from "./PlayersPanel";
import { StatsPanel } from "./StatsPanel";
import { TournamentsPanel } from "./TournamentsPanel";
import type { Match, Player, Tournament } from "./types";
import { useApi } from "./useApi";

const TABS = [
  { id: "matches", label: "Mecze" },
  { id: "stats", label: "Statystyki" },
  { id: "pairs", label: "Pary" },
  { id: "tournaments", label: "Turnieje" },
  { id: "players", label: "Gracze" },
] as const;
type TabId = (typeof TABS)[number]["id"];

export function ResultsView() {
  const [tab, setTab] = useState<TabId>("matches");
  const players = useApi<Player[]>("/players");
  const tournaments = useApi<Tournament[]>("/tournaments");
  const matches = useApi<Match[]>("/matches?limit=500");

  const error = players.error ?? tournaments.error ?? matches.error;
  if (error) return <p className="text-red-600">{error}</p>;
  if (!players.data || !tournaments.data || !matches.data)
    return <p className="text-neutral-500">Ładowanie…</p>;

  return (
    <div className="space-y-6">
      <nav className="flex flex-wrap gap-1 border-b">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`px-3 py-2 text-sm ${tab === t.id ? "border-b-2 border-neutral-900 font-medium" : "text-neutral-500"}`}
          >
            {t.label}
          </button>
        ))}
      </nav>

      {tab === "matches" && (
        <div className="space-y-4">
          <MatchForm
            key={players.data.length}
            players={players.data}
            tournaments={tournaments.data}
            onSaved={matches.reload}
          />
          <MatchList matches={matches.data} players={players.data} onChange={matches.reload} />
        </div>
      )}
      {tab === "stats" && <StatsPanel key={matches.version} players={players.data} />}
      {tab === "pairs" && <PairsPanel key={matches.version} />}
      {tab === "tournaments" && (
        <TournamentsPanel tournaments={tournaments.data} onChange={tournaments.reload} />
      )}
      {tab === "players" && <PlayersPanel players={players.data} onChange={players.reload} />}
    </div>
  );
}
