export const MONTHS_SHORT = [
  "sty",
  "lut",
  "mar",
  "kwi",
  "maj",
  "cze",
  "lip",
  "sie",
  "wrz",
  "paź",
  "lis",
  "gru",
];

const plural = new Intl.PluralRules("pl");

/** "1 gra", "3 gry", "5 gier" */
export function gamesLabel(n: number): string {
  const form = plural.select(n);
  if (n === 1) return "1 gra";
  return `${n} ${form === "few" ? "gry" : "gier"}`;
}

/** 5400 -> "1 h 30 min", 1800 -> "30 min" */
export function formatDuration(seconds: number): string {
  const totalMin = Math.round(seconds / 60);
  const h = Math.floor(totalMin / 60);
  const min = totalMin % 60;
  if (h === 0) return `${min} min`;
  return min === 0 ? `${h} h` : `${h} h ${min} min`;
}

export function formatNumber(n: number): string {
  return new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 0 }).format(n);
}

/** Strava podaje czas lokalny gry; pokazujemy go bez przeliczania strefy. */
export function formatGameDate(isoLocal: string): string {
  const [date = "", time = ""] = isoLocal.split("T");
  const [y, m, d] = date.split("-");
  return `${d}.${m}.${y}, ${time.slice(0, 5)}`;
}
