import type { Schemas } from "@/lib/api";

export function formatBytes(bytes: number): string {
  if (bytes <= 0) return "0 MB";
  if (bytes >= 1024 ** 3) return `${(bytes / 1024 ** 3).toFixed(1)} GB`;
  if (bytes >= 1024 ** 2) return `${Math.round(bytes / 1024 ** 2)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

/** 312000 -> "5:12", 3725000 -> "1:02:05" */
export function formatPosition(ms: number): string {
  const total = Math.floor(ms / 1000);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = String(total % 60).padStart(2, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleString("pl-PL", { dateStyle: "medium", timeStyle: "short" });
}

export function videoTitle(v: { title: string | null; original_name: string | null }): string {
  return v.title ?? v.original_name ?? "Nagranie bez nazwy";
}

export const VIDEO_STATUS_LABEL: Record<Schemas["VideoStatus"], string> = {
  uploading: "Wgrywanie niedokończone",
  uploaded: "Wgrane",
  failed: "Błąd wgrywania",
  deleted: "Usunięte",
};

export const ANALYSIS_STATUS_LABEL: Record<Schemas["AnalysisJobStatus"], string> = {
  queued: "W kolejce do analizy",
  submitted: "Wysłane do analizy",
  processing: "Analiza trwa",
  completed: "Analiza gotowa",
  failed: "Błąd analizy",
  canceled: "Analiza anulowana",
};

export const ANALYSIS_PENDING: ReadonlySet<Schemas["AnalysisJobStatus"]> = new Set([
  "queued",
  "submitted",
  "processing",
]);

export const HIGHLIGHT_LABEL: Record<string, string> = {
  winner: "Winner",
  rally: "Wymiana",
  smash: "Smecz",
  volley: "Wolej",
  lob: "Lob",
  error: "Błąd",
  other: "Inne",
};

/** Etykiety znanych statystyk; nieznane klucze z usługi analizy pokazujemy tak, jak przyszły. */
export const STAT_LABEL: Record<string, string> = {
  rallies: "Liczba wymian",
  longest_rally_shots: "Najdłuższa wymiana (uderzenia)",
};
