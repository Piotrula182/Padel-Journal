import { formatDuration, formatGameDate, formatNumber } from "./format";
import type { GamesPage } from "./types";

export function GamesList({ page }: { page: GamesPage }) {
  if (page.items.length === 0) {
    return <p className="text-sm text-muted">Brak gier padla w Stravie.</p>;
  }
  return (
    <section className="card">
      <h2 className="border-b border-line px-4 py-3 text-sm font-medium">
        Historia gier{" "}
        <span className="text-muted">
          (ostatnie {page.items.length} z {page.total})
        </span>
      </h2>
      <ul className="divide-y divide-line">
        {page.items.map((g) => (
          <li key={g.id} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 px-4 py-3">
            <div className="min-w-0">
              <p className="truncate font-medium">{g.name || "Padel"}</p>
              <p className="text-xs text-muted">{formatGameDate(g.start_date_local)}</p>
            </div>
            <div className="flex flex-wrap gap-x-4 gap-y-1 whitespace-nowrap text-sm tabular-nums text-muted">
              <span>{formatDuration(g.elapsed_time_s)}</span>
              <span>{g.calories != null ? `${formatNumber(g.calories)} kcal` : "– kcal"}</span>
              {g.average_heartrate != null ? <span>{formatNumber(g.average_heartrate)} bpm</span> : null}
              <a
                href={`https://www.strava.com/activities/${g.strava_id}`}
                target="_blank"
                rel="noreferrer"
                className="font-medium text-strava underline"
              >
                Zobacz w Strava
              </a>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
