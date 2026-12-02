"use client";

import { type FormEvent, useState } from "react";
import { api } from "@/lib/api";
import type { CourtSide, MatchIn, Player, Team, Tournament } from "./types";
import { errorMessage } from "./useApi";

type Slot = { playerId: string; side: CourtSide | "" };
const SLOTS: { team: Team; label: string }[] = [
  { team: "a", label: "Drużyna A" },
  { team: "a", label: "Drużyna A" },
  { team: "b", label: "Drużyna B" },
  { team: "b", label: "Drużyna B" },
];

function nowLocal(): string {
  const d = new Date();
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 16);
}

export function MatchForm({
  players,
  tournaments,
  onSaved,
}: {
  players: Player[];
  tournaments: Tournament[];
  onSaved: () => void;
}) {
  const self = players.find((p) => p.is_self);
  const [playedAt, setPlayedAt] = useState(nowLocal);
  const [scoring, setScoring] = useState<"sets" | "points">("sets");
  const [sets, setSets] = useState<[string, string][]>([
    ["", ""],
    ["", ""],
    ["", ""],
  ]);
  const [points, setPoints] = useState<[string, string]>(["", ""]);
  const [slots, setSlots] = useState<Slot[]>([
    { playerId: self?.id ?? "", side: "" },
    { playerId: "", side: "" },
    { playerId: "", side: "" },
    { playerId: "", side: "" },
  ]);
  const [tournamentId, setTournamentId] = useState("");
  const [roundNo, setRoundNo] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  // Klucz idempotencji: ten sam przy ponownej próbie po błędzie, nowy po udanym zapisie.
  const [clientId, setClientId] = useState(() => crypto.randomUUID());

  function setSlot(i: number, patch: Partial<Slot>) {
    setSlots((s) => s.map((x, j) => (j === i ? { ...x, ...patch } : x)));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (scoring === "sets" && sets.some(([a, b]) => (a === "") !== (b === ""))) {
      setError("Uzupełnij oba wyniki w każdym wpisanym secie.");
      return;
    }
    const filledSets = sets.filter(([a, b]) => a !== "" && b !== "").map(([a, b]) => ({ a: +a, b: +b }));
    const body: MatchIn = {
      id: clientId, // powtórzone wysłanie nie zdubluje meczu
      played_at: new Date(playedAt).toISOString(),
      scoring,
      sets: scoring === "sets" ? filledSets : null,
      points_a: scoring === "points" ? +points[0] : null,
      points_b: scoring === "points" ? +points[1] : null,
      tournament_id: tournamentId || null,
      round_no: tournamentId && roundNo ? +roundNo : null,
      notes: notes || null,
      players: slots.map((s, i) => ({
        player_id: s.playerId,
        team: SLOTS[i]?.team ?? "a",
        side: s.side || null,
      })),
    };
    setSaving(true);
    try {
      await api("/matches", { method: "POST", body: JSON.stringify(body) });
      setError(null);
      setClientId(crypto.randomUUID());
      setSets([
        ["", ""],
        ["", ""],
        ["", ""],
      ]);
      setPoints(["", ""]);
      setNotes("");
      onSaved();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  const input = "rounded border px-2 py-1";
  return (
    <form onSubmit={submit} className="space-y-4 rounded border bg-white p-4">
      <h2 className="font-semibold">Dodaj mecz</h2>
      <div className="flex flex-wrap gap-3">
        <label className="text-sm">
          Data
          <input
            type="datetime-local"
            value={playedAt}
            onChange={(e) => setPlayedAt(e.target.value)}
            required
            className={`ml-2 ${input}`}
          />
        </label>
        <label className="text-sm">
          Wynik
          <select
            value={scoring}
            onChange={(e) => setScoring(e.target.value as "sets" | "points")}
            className={`ml-2 ${input}`}
          >
            <option value="sets">sety i gemy</option>
            <option value="points">punkty (americano)</option>
          </select>
        </label>
        <label className="text-sm">
          Turniej
          <select
            value={tournamentId}
            onChange={(e) => setTournamentId(e.target.value)}
            className={`ml-2 ${input}`}
          >
            <option value="">brak</option>
            {tournaments.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
        </label>
        {tournamentId && (
          <label className="text-sm">
            Runda
            <input
              type="number"
              min={1}
              max={99}
              value={roundNo}
              onChange={(e) => setRoundNo(e.target.value)}
              className={`ml-2 w-16 ${input}`}
            />
          </label>
        )}
      </div>

      <div className="grid gap-2 sm:grid-cols-2">
        {slots.map((slot, i) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: stałe 4 miejsca na korcie
          <div key={i} className="flex items-center gap-2">
            <span className="w-24 text-sm text-neutral-500">{SLOTS[i]?.label}</span>
            <select
              value={slot.playerId}
              onChange={(e) => setSlot(i, { playerId: e.target.value })}
              required
              className={`flex-1 ${input}`}
            >
              <option value="">wybierz gracza</option>
              {players.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <select
              value={slot.side}
              onChange={(e) => setSlot(i, { side: e.target.value as CourtSide | "" })}
              className={input}
              title="Strona kortu"
            >
              <option value="">strona?</option>
              <option value="left">lewa</option>
              <option value="right">prawa</option>
            </select>
          </div>
        ))}
      </div>

      {scoring === "sets" ? (
        <div className="flex items-center gap-3 text-sm">
          <span className="text-neutral-500">Sety (A:B)</span>
          {sets.map(([a, b], i) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: kolejne sety
            <span key={i} className="flex items-center gap-1">
              <input
                type="number"
                min={0}
                max={99}
                value={a}
                onChange={(e) => setSets((s) => s.map((x, j) => (j === i ? [e.target.value, x[1]] : x)))}
                className={`w-14 ${input}`}
                required={i === 0}
              />
              :
              <input
                type="number"
                min={0}
                max={99}
                value={b}
                onChange={(e) => setSets((s) => s.map((x, j) => (j === i ? [x[0], e.target.value] : x)))}
                className={`w-14 ${input}`}
                required={i === 0}
              />
            </span>
          ))}
        </div>
      ) : (
        <div className="flex items-center gap-2 text-sm">
          <span className="text-neutral-500">Punkty A:B</span>
          <input
            type="number"
            min={0}
            max={999}
            value={points[0]}
            onChange={(e) => setPoints([e.target.value, points[1]])}
            required
            className={`w-16 ${input}`}
          />
          :
          <input
            type="number"
            min={0}
            max={999}
            value={points[1]}
            onChange={(e) => setPoints([points[0], e.target.value])}
            required
            className={`w-16 ${input}`}
          />
        </div>
      )}

      <textarea
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
        placeholder="Notatki (opcjonalnie)"
        maxLength={5000}
        className={`w-full ${input}`}
      />
      {error && <p className="text-sm text-red-600">{error}</p>}
      <button type="submit" disabled={saving} className="rounded bg-neutral-900 px-4 py-1.5 text-white">
        {saving ? "Zapisuję…" : "Zapisz mecz"}
      </button>
    </form>
  );
}
