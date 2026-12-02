"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { MatchList } from "@/features/results/MatchList";
import type { Match, Player, PlayerStats } from "@/features/results/types";
import { useApi } from "@/features/results/useApi";
import { formatDuration, formatNumber, gamesLabel } from "@/features/strava/format";
import type { Dashboard, StravaStatus } from "@/features/strava/types";
import { formatBytes, formatDate, videoTitle } from "@/features/videos/format";
import type { Schemas } from "@/lib/api";

const LOADING = "…";

function Tile({
  href,
  label,
  value,
  children,
}: {
  href: string;
  label: string;
  value: string;
  children?: ReactNode;
}) {
  return (
    <Link href={href} className="card block p-4 transition-colors hover:border-accent">
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-1 text-3xl font-semibold">{value}</p>
      <p className="mt-1 text-sm text-muted">{children}</p>
    </Link>
  );
}

function Section({ title, href, children }: { title: string; href: string; children: ReactNode }) {
  return (
    <section>
      <div className="mb-2 flex items-baseline justify-between">
        <h2 className="font-medium">{title}</h2>
        <Link href={href} className="text-sm text-accent hover:underline">
          Wszystkie →
        </Link>
      </div>
      {children}
    </section>
  );
}

/** Podsumowanie: wyłącznie liczby policzone przez API z zapisanych danych. */
export function HomeDashboard() {
  const stats = useApi<PlayerStats>("/stats/player");
  const players = useApi<Player[]>("/players");
  const matches = useApi<Match[]>("/matches?limit=5");
  const videos = useApi<Schemas["VideoOut"][]>("/videos");
  const quota = useApi<Schemas["QuotaOut"]>("/videos/quota");
  const strava = useApi<StravaStatus>("/strava/status");
  const dashboard = useApi<Dashboard>(strava.data?.connected ? "/strava/dashboard" : null);

  const error =
    stats.error ??
    players.error ??
    matches.error ??
    videos.error ??
    quota.error ??
    strava.error ??
    dashboard.error;
  const record = stats.data?.overall;
  const notes = videos.data?.reduce((sum, v) => sum + v.notes_count, 0) ?? 0;

  return (
    <div className="space-y-8">
      {error && <p className="text-sm text-danger">{error}</p>}

      <div className="grid gap-3 sm:grid-cols-3">
        <Tile href="/results" label="Twoje mecze" value={record ? String(record.matches) : LOADING}>
          {record && record.matches > 0 ? (
            <>
              W–R–P {record.wins}–{record.draws}–{record.losses}
              {record.win_rate != null && ` · ${Math.round(record.win_rate * 100)}% wygranych`}{" "}
              {record.low_sample && <span className="badge-warn">mała próba</span>}
            </>
          ) : (
            record && "Dodaj pierwszy wynik"
          )}
        </Tile>
        <Tile href="/videos" label="Nagrania" value={videos.data ? String(videos.data.length) : LOADING}>
          {quota.data &&
            `${formatBytes(quota.data.used_bytes)} z ${formatBytes(quota.data.quota_bytes)} · notatki: ${notes}`}
        </Tile>
        <Tile
          href="/strava"
          label={dashboard.data ? `Gry ze Stravy, ${dashboard.data.year}` : "Strava"}
          value={dashboard.data ? String(dashboard.data.totals.games) : strava.data ? "–" : LOADING}
        >
          {dashboard.data
            ? `${formatDuration(dashboard.data.totals.total_time_s)} · ${formatNumber(dashboard.data.totals.total_calories)} kcal · łącznie ${gamesLabel(dashboard.data.all_time_games)}`
            : strava.data && !strava.data.connected && "Połącz konto, żeby zobaczyć gry"}
        </Tile>
      </div>

      <Section title="Ostatnie mecze" href="/results">
        {matches.data && players.data ? (
          <MatchList matches={matches.data} players={players.data} />
        ) : (
          <p className="text-sm text-muted">{matches.error ? "Brak danych." : "Ładowanie…"}</p>
        )}
      </Section>

      <Section title="Ostatnie nagrania" href="/videos">
        {videos.data?.length === 0 && <p className="text-sm text-muted">Brak nagrań.</p>}
        {videos.data && videos.data.length > 0 && (
          <ul className="grid gap-3 sm:grid-cols-3">
            {videos.data.slice(0, 3).map((v) => (
              <li key={v.id}>
                <Link
                  href={v.status === "uploaded" ? `/videos/${v.id}` : "/videos"}
                  className="card block p-4 transition-colors hover:border-accent"
                >
                  <p className="truncate font-medium">{videoTitle(v)}</p>
                  <p className="mt-1 text-sm text-muted">
                    {formatDate(v.created_at)} · notatki: {v.notes_count}
                  </p>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}
