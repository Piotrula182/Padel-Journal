import { formatDuration, formatNumber } from "./format";
import type { Totals } from "./types";

function Tile({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="rounded-lg border border-neutral-200 bg-white p-4">
      <p className="text-sm text-neutral-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
      {note ? <p className="mt-1 text-xs text-neutral-500">{note}</p> : null}
    </div>
  );
}

export function StatTiles({ totals }: { totals: Totals }) {
  const caloriesNote =
    totals.games > 0 && totals.games_with_calories < totals.games
      ? `z ${totals.games_with_calories} z ${totals.games} gier (reszta bez danych w Stravie)`
      : undefined;
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
      <Tile label="Gry" value={formatNumber(totals.games)} />
      <Tile
        label="Czas gry"
        value={formatDuration(totals.total_time_s)}
        note={totals.avg_time_s ? `średnio ${formatDuration(totals.avg_time_s)}` : undefined}
      />
      <Tile
        label="Spalone kalorie"
        value={`${formatNumber(totals.total_calories)} kcal`}
        note={caloriesNote}
      />
      <Tile
        label="Średnie tętno"
        value={totals.avg_heartrate ? `${formatNumber(totals.avg_heartrate)} bpm` : "brak"}
        note={totals.max_heartrate ? `maks. ${formatNumber(totals.max_heartrate)} bpm` : undefined}
      />
    </div>
  );
}
