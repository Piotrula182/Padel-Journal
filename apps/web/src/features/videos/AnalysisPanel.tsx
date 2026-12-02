import type { Schemas } from "@/lib/api";
import { ANALYSIS_STATUS_LABEL, formatPosition, HIGHLIGHT_LABEL, STAT_LABEL } from "./format";

type Props = {
  analysis: Schemas["AnalysisOut"] | null;
  onSeek: (ms: number) => void;
};

/** Wynik z zewnętrznej usługi analizy. Pokazujemy tylko to, co usługa zwróciła, bez dopowiadania. */
export function AnalysisPanel({ analysis, onSeek }: Props) {
  if (!analysis) {
    return <p className="text-sm text-neutral-500">Analiza jeszcze nie została zlecona.</p>;
  }
  if (analysis.status !== "completed") {
    return (
      <p className="text-sm text-neutral-600">
        {ANALYSIS_STATUS_LABEL[analysis.status]}
        {analysis.status === "failed" && analysis.error ? `: ${analysis.error}` : "."}
      </p>
    );
  }

  const stats = Object.entries(analysis.stats ?? {}).filter(
    ([, v]) => typeof v === "number" || typeof v === "string",
  );

  return (
    <div className="space-y-4">
      <section>
        <h3 className="text-sm font-medium text-neutral-700">Highlighty</h3>
        {analysis.highlights.length === 0 && <p className="text-sm text-neutral-500">Brak highlightów.</p>}
        <ul className="mt-2 flex flex-wrap gap-2">
          {analysis.highlights.map((h) => (
            <li key={h.id}>
              <button
                type="button"
                onClick={() => onSeek(h.start_ms)}
                className="rounded-full border border-neutral-300 bg-white px-3 py-1 text-sm hover:border-emerald-600"
              >
                <span className="font-mono">{formatPosition(h.start_ms)}</span>{" "}
                {HIGHLIGHT_LABEL[h.type] ?? h.type}
              </button>
            </li>
          ))}
        </ul>
      </section>
      {stats.length > 0 && (
        <section>
          <h3 className="text-sm font-medium text-neutral-700">Statystyki</h3>
          <dl className="mt-2 grid grid-cols-2 gap-2 text-sm">
            {stats.map(([key, value]) => (
              <div key={key} className="rounded-lg bg-white p-2 ring-1 ring-neutral-200">
                <dt className="text-neutral-500">{STAT_LABEL[key] ?? key}</dt>
                <dd className="font-medium">{String(value)}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}
      <p className="text-xs text-neutral-500">Źródło: {analysis.provider}</p>
    </div>
  );
}
