import { formatDuration, formatNumber, gamesLabel, MONTHS_SHORT } from "./format";
import type { MonthSummary } from "./types";

const CHART_HEIGHT = 160;

/** Liczba gier w każdym miesiącu: jedna seria, słupki z dymkiem po najechaniu. Tabela niżej dla czytników. */
export function MonthlyChart({ months, year }: { months: MonthSummary[]; year: number }) {
  const max = Math.max(1, ...months.map((m) => m.games));
  return (
    <figure className="rounded-lg border border-neutral-200 bg-white p-4">
      <figcaption className="text-sm font-medium">Gry w miesiącach, {year}</figcaption>
      <div className="mt-10 flex items-end gap-0.5" style={{ height: CHART_HEIGHT }} aria-hidden="true">
        {months.map((m) => (
          <div key={m.month} className="group relative flex h-full flex-1 flex-col justify-end">
            <div
              className="rounded-t bg-orange-600 transition-opacity group-hover:opacity-80"
              style={{ height: m.games ? `${(m.games / max) * 100}%` : 0 }}
            />
            {m.games > 0 ? (
              <span className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-1 hidden -translate-x-1/2 whitespace-nowrap rounded bg-neutral-900 px-2 py-1 text-xs text-white group-hover:block">
                {MONTHS_SHORT[m.month - 1]}: {gamesLabel(m.games)}, {formatDuration(m.total_time_s)},{" "}
                {formatNumber(m.total_calories)} kcal
              </span>
            ) : null}
          </div>
        ))}
      </div>
      <div className="mt-1 flex gap-0.5 border-t border-neutral-200 pt-1 text-center text-xs text-neutral-500">
        {months.map((m) => (
          <span key={m.month} className="flex-1">
            {MONTHS_SHORT[m.month - 1]}
          </span>
        ))}
      </div>
      <details className="mt-4 text-sm">
        <summary className="cursor-pointer text-neutral-600">Pokaż tabelę</summary>
        <table className="mt-2 w-full text-left tabular-nums">
          <thead className="text-neutral-500">
            <tr>
              <th className="py-1 font-normal">Miesiąc</th>
              <th className="py-1 font-normal">Gry</th>
              <th className="py-1 font-normal">Czas</th>
              <th className="py-1 font-normal">Kalorie</th>
            </tr>
          </thead>
          <tbody>
            {months.map((m) => (
              <tr key={m.month} className="border-t border-neutral-100">
                <td className="py-1">{MONTHS_SHORT[m.month - 1]}</td>
                <td className="py-1">{m.games}</td>
                <td className="py-1">{m.games ? formatDuration(m.total_time_s) : "–"}</td>
                <td className="py-1">{m.games ? `${formatNumber(m.total_calories)} kcal` : "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
