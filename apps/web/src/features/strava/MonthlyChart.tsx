import { formatDuration, formatNumber, gamesLabel, MONTHS_SHORT } from "./format";
import type { MonthSummary } from "./types";

const CHART_HEIGHT = 160;

/** Liczba gier w każdym miesiącu: jedna seria, słupki z dymkiem po najechaniu. Tabela niżej dla czytników. */
export function MonthlyChart({ months, year }: { months: MonthSummary[]; year: number }) {
  const max = Math.max(1, ...months.map((m) => m.games));
  return (
    <figure className="card p-4">
      <figcaption className="text-sm font-medium">Gry w miesiącach, {year}</figcaption>
      <div className="mt-10 flex items-end gap-0.5" style={{ height: CHART_HEIGHT }} aria-hidden="true">
        {months.map((m) => (
          <div key={m.month} className="group relative flex h-full flex-1 flex-col justify-end">
            <div
              className="rounded-t bg-chart transition-opacity group-hover:opacity-80"
              style={{ height: m.games ? `${(m.games / max) * 100}%` : 0 }}
            />
            {m.games > 0 ? (
              <span className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-1 hidden -translate-x-1/2 whitespace-nowrap rounded border bg-raised px-2 py-1 text-xs text-fg group-hover:block">
                {MONTHS_SHORT[m.month - 1]}: {gamesLabel(m.games)}, {formatDuration(m.total_time_s)},{" "}
                {formatNumber(m.total_calories)} kcal
              </span>
            ) : null}
          </div>
        ))}
      </div>
      <div className="mt-1 flex gap-0.5 border-t border-line pt-1 text-center text-xs text-muted">
        {months.map((m) => (
          <span key={m.month} className="flex-1">
            {MONTHS_SHORT[m.month - 1]}
          </span>
        ))}
      </div>
      <details className="mt-4 text-sm">
        <summary className="cursor-pointer text-muted">Pokaż tabelę</summary>
        <table className="mt-2 w-full text-left tabular-nums">
          <thead className="text-muted">
            <tr>
              <th className="py-1 font-normal">Miesiąc</th>
              <th className="py-1 font-normal">Gry</th>
              <th className="py-1 font-normal">Czas</th>
              <th className="py-1 font-normal">Kalorie</th>
            </tr>
          </thead>
          <tbody>
            {months.map((m) => (
              <tr key={m.month} className="border-t border-line">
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
