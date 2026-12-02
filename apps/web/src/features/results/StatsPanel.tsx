"use client";

import { type ReactNode, useState } from "react";
import { RecordCells, RecordHeaders, SampleNote } from "./RecordCells";
import type { MatchRecord, Player, PlayerStats } from "./types";
import { sideLabel } from "./types";
import { useApi } from "./useApi";

function Table({
  title,
  rows,
}: {
  title: string;
  rows: { key: string; label: ReactNode; record: MatchRecord }[];
}) {
  return (
    <div className="overflow-x-auto">
      <h3 className="mb-1 font-medium">{title}</h3>
      {rows.length === 0 ? (
        <p className="text-sm text-neutral-500">Brak danych.</p>
      ) : (
        <table className="w-full rounded border bg-white text-sm">
          <thead className="bg-neutral-100 text-neutral-600">
            <tr>
              <th className="px-2 py-1 text-left">&nbsp;</th>
              <RecordHeaders />
            </tr>
          </thead>
          <tbody className="divide-y">
            {rows.map((r) => (
              <tr key={r.key}>
                <td className="px-2 py-1">{r.label}</td>
                <RecordCells record={r.record} />
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

export function StatsPanel({ players }: { players: Player[] }) {
  const [playerId, setPlayerId] = useState("");
  const { data, error } = useApi<PlayerStats>(
    playerId ? `/stats/player?player_id=${playerId}` : "/stats/player",
  );

  return (
    <section className="space-y-5">
      <label className="text-sm">
        Gracz
        <select
          value={playerId}
          onChange={(e) => setPlayerId(e.target.value)}
          className="ml-2 rounded border px-2 py-1"
        >
          {players.map((p) => (
            <option key={p.id} value={p.is_self ? "" : p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </label>
      {error && <p className="text-sm text-red-600">{error}</p>}
      {data && (
        <>
          <SampleNote minSample={data.min_sample} />
          <Table title="Ogółem" rows={[{ key: "all", label: data.player.name, record: data.overall }]} />
          <Table
            title="Według strony kortu"
            rows={data.by_side.map((r) => ({
              key: String(r.side),
              label: sideLabel(r.side),
              record: r.record,
            }))}
          />
          <Table
            title="Z partnerem"
            rows={data.by_partner.map((r) => ({
              key: r.partner.player_id,
              label: r.partner.name,
              record: r.record,
            }))}
          />
          <Table
            title="Z partnerem i na stronie"
            rows={data.by_partner_and_side.map((r) => ({
              key: `${r.partner.player_id}-${r.side}`,
              label: `${r.partner.name}, ${data.player.name} na stronie: ${sideLabel(r.side)}`,
              record: r.record,
            }))}
          />
          <Table
            title="Przeciwko graczowi"
            rows={data.by_opponent.map((r) => ({
              key: r.opponent.player_id,
              label: r.opponent.name,
              record: r.record,
            }))}
          />
          <Table
            title="Przeciwko parze"
            rows={data.by_opponent_pair.map((r) => ({
              key: r.opponents.map((o) => o.player_id).join("-"),
              label: r.opponents.map((o) => o.name).join(" / "),
              record: r.record,
            }))}
          />
        </>
      )}
    </section>
  );
}
