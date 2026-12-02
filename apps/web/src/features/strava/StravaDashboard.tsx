import Link from "next/link";
import { apiServer } from "@/lib/api-server";
import { formatDuration, gamesLabel } from "./format";
import { GamesList } from "./GamesList";
import { MonthlyChart } from "./MonthlyChart";
import { StatTiles } from "./StatTiles";
import { ConnectButton, DisconnectButton, SyncButton } from "./StravaActions";
import type { Dashboard, GamesPage, StravaStatus } from "./types";

const STATUS_MESSAGES: Record<string, string> = {
  denied: "Nie udzielono dostępu w Stravie.",
  missing_scope: "Zaznacz w Stravie dostęp do aktywności, inaczej nie zobaczymy Twoich gier.",
  already_connected: "To konto Stravy jest już połączone z innym użytkownikiem.",
  error: "Nie udało się połączyć ze Stravą. Spróbuj ponownie.",
};

export async function StravaDashboard({ year, status }: { year?: number; status?: string }) {
  const stravaStatus = await apiServer<StravaStatus>("/strava/status");
  const notice = status ? STATUS_MESSAGES[status] : undefined;

  if (!stravaStatus.connected) {
    return (
      <div className="space-y-4">
        {notice ? <p className="rounded-md bg-amber-50 p-3 text-sm text-amber-900">{notice}</p> : null}
        <div className="rounded-lg border border-neutral-200 bg-white p-6">
          <p className="text-neutral-700">
            Połącz konto Strava, a gry zapisane jako <strong>Padel</strong> trafią tutaj: liczba gier, czas,
            kalorie i widok miesięczny. Twoje dane widzisz tylko Ty.
          </p>
          <div className="mt-4">
            <ConnectButton />
          </div>
        </div>
      </div>
    );
  }

  const query = year ? `?year=${year}` : "";
  const [dashboard, games] = await Promise.all([
    apiServer<Dashboard>(`/strava/dashboard${query}`),
    apiServer<GamesPage>("/strava/games?limit=20"),
  ]);
  const years = dashboard.available_years.includes(dashboard.year)
    ? dashboard.available_years
    : [dashboard.year, ...dashboard.available_years];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-sm text-neutral-600">
            Połączono jako <strong>{stravaStatus.athlete_name ?? "zawodnik Strava"}</strong>. Łącznie{" "}
            {gamesLabel(dashboard.all_time_games)}, {formatDuration(dashboard.all_time_time_s)}.
          </p>
          <nav className="mt-2 flex flex-wrap gap-2" aria-label="Rok">
            {years.map((y) => (
              <Link
                key={y}
                href={`/strava?year=${y}`}
                aria-current={y === dashboard.year ? "page" : undefined}
                className={`rounded-full px-3 py-1 text-sm ${
                  y === dashboard.year
                    ? "bg-neutral-900 text-white"
                    : "bg-white text-neutral-700 hover:bg-neutral-100"
                }`}
              >
                {y}
              </Link>
            ))}
          </nav>
        </div>
        <SyncButton autoStart={status === "connected"} />
      </div>

      <StatTiles totals={dashboard.totals} />
      <MonthlyChart months={dashboard.months} year={dashboard.year} />
      <GamesList page={games} />

      <footer className="flex flex-wrap items-center justify-between gap-2 text-xs text-neutral-500">
        <span>Dane: Strava</span>
        <DisconnectButton />
      </footer>
    </div>
  );
}
