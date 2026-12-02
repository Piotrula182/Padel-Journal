"use client";

import { RecordCells, RecordHeaders, SampleNote } from "./RecordCells";
import type { Leaderboard, Pairs } from "./types";
import { useApi } from "./useApi";

export function PairsPanel() {
  const pairs = useApi<Pairs>("/stats/pairs");
  const board = useApi<Leaderboard>("/stats/leaderboard");

  return (
    <section className="space-y-5 overflow-x-auto">
      {pairs.data && <SampleNote minSample={pairs.data.min_sample} />}
      {(pairs.error || board.error) && <p className="text-sm text-red-600">{pairs.error ?? board.error}</p>}
      <h3 className="font-medium">Pary</h3>
      <table className="w-full rounded border bg-white text-sm">
        <thead className="bg-neutral-100 text-neutral-600">
          <tr>
            <th className="px-2 py-1 text-left">Para / ustawienie (lewa · prawa)</th>
            <RecordHeaders />
          </tr>
        </thead>
        <tbody>
          {pairs.data?.pairs.flatMap((p) => [
            <tr key={p.players.map((x) => x.player_id).join("-")} className="border-t">
              <td className="px-2 py-1 font-medium">{p.players.map((x) => x.name).join(" / ")}</td>
              <RecordCells record={p.record} />
            </tr>,
            ...p.arrangements.map((a) => (
              <tr
                key={`${p.players.map((x) => x.player_id).join("-")}-${a.left?.player_id}-${a.right?.player_id}`}
                className="text-neutral-600"
              >
                <td className="py-1 pl-6 pr-2">
                  {a.left && a.right ? `${a.left.name} · ${a.right.name}` : "strony nieznane"}
                </td>
                <RecordCells record={a.record} />
              </tr>
            )),
          ])}
        </tbody>
      </table>

      <h3 className="font-medium">Wszyscy gracze</h3>
      <table className="w-full rounded border bg-white text-sm">
        <thead className="bg-neutral-100 text-neutral-600">
          <tr>
            <th className="px-2 py-1 text-left">Gracz</th>
            <RecordHeaders />
          </tr>
        </thead>
        <tbody className="divide-y">
          {board.data?.rows.map((r) => (
            <tr key={r.player.player_id}>
              <td className="px-2 py-1">{r.player.name}</td>
              <RecordCells record={r.record} />
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
