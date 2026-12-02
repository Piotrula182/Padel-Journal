/**
 * Typy odpowiedzi modułu Strava (odpowiadają apps/api/src/padel_api/strava/schemas.py).
 * Po wygenerowaniu src/lib/api-types.ts z OpenAPI można je zastąpić typami z tego pliku.
 */
export type StravaStatus = {
  connected: boolean;
  athlete_name: string | null;
  last_synced_at: string | null;
};

export type SyncResult = {
  imported: number;
  updated: number;
  details_fetched: number;
  details_pending: number;
  rate_limited: boolean;
};

export type Game = {
  id: string;
  strava_id: number;
  name: string;
  start_date_local: string;
  elapsed_time_s: number;
  calories: number | null;
  average_heartrate: number | null;
  max_heartrate: number | null;
};

export type GamesPage = { items: Game[]; total: number };

export type Totals = {
  games: number;
  total_time_s: number;
  avg_time_s: number | null;
  total_calories: number;
  games_with_calories: number;
  avg_heartrate: number | null;
  max_heartrate: number | null;
};

export type MonthSummary = {
  month: number;
  games: number;
  total_time_s: number;
  total_calories: number;
};

export type Dashboard = {
  year: number;
  available_years: number[];
  totals: Totals;
  months: MonthSummary[];
  all_time_games: number;
  all_time_time_s: number;
};
