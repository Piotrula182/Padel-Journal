import type { MatchRecord } from "./types";

function pct(x: number | null | undefined): string {
  return x == null ? "–" : `${Math.round(x * 100)}%`;
}

/** Nagłówki kolumn pasujące do <RecordCells>. */
export function RecordHeaders() {
  return (
    <>
      <th className="px-2 py-1 text-right">Mecze</th>
      <th className="px-2 py-1 text-right">W–R–P</th>
      <th className="px-2 py-1 text-right">% wygranych</th>
      <th className="px-2 py-1 text-right" title="95% przedział Wilsona: zakres zgodny z danymi">
        Zakres 95%
      </th>
      <th className="px-2 py-1 text-right">Gemy / punkty</th>
    </>
  );
}

/** Bilans liczony wprost z zapisanych meczów, z liczbą próbek i ostrzeżeniem przy małej próbie. */
export function RecordCells({ record }: { record: MatchRecord }) {
  const games = record.games_for + record.games_against > 0;
  const points = record.points_for + record.points_against > 0;
  return (
    <>
      <td className="px-2 py-1 text-right tabular-nums">
        {record.matches}
        {record.low_sample && (
          <span
            className="ml-1 rounded bg-amber-100 px-1 text-xs text-amber-800"
            title="Za mało meczów, żeby wyciągać wnioski"
          >
            mała próba
          </span>
        )}
      </td>
      <td className="px-2 py-1 text-right tabular-nums">
        {record.wins}–{record.draws}–{record.losses}
      </td>
      <td className="px-2 py-1 text-right tabular-nums">{pct(record.win_rate)}</td>
      <td className="px-2 py-1 text-right tabular-nums text-neutral-500">
        {record.win_rate_ci95_low == null
          ? "–"
          : `${pct(record.win_rate_ci95_low)}–${pct(record.win_rate_ci95_high)}`}
      </td>
      <td className="px-2 py-1 text-right tabular-nums text-neutral-500">
        {games && `${record.games_for}:${record.games_against}`}
        {games && points && " · "}
        {points && `${record.points_for}:${record.points_against} pkt`}
      </td>
    </>
  );
}

export function SampleNote({ minSample }: { minSample: number }) {
  return (
    <p className="text-xs text-neutral-500">
      Wszystkie liczby to zliczenia zapisanych meczów, bez prognoz i interpretacji. W–R–P: wygrane, remisy,
      porażki. „Zakres 95%” pokazuje, jak bardzo wynik może być dziełem przypadku. Poniżej {minSample} meczów
      oznaczamy małą próbę.
    </p>
  );
}
