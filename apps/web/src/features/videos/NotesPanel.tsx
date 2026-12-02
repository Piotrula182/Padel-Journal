"use client";

import { useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { formatPosition } from "./format";

type Note = Schemas["NoteOut"];

type Props = {
  videoId: string;
  notes: Note[];
  currentMs: number;
  onSeek: (ms: number) => void;
  onChange: (notes: Note[]) => void;
};

function sortNotes(notes: Note[]): Note[] {
  // Najpierw notatki przypięte do momentu (chronologicznie), potem ogólne.
  return [...notes].sort((a, b) => {
    if (a.position_ms === null) return b.position_ms === null ? a.created_at.localeCompare(b.created_at) : 1;
    if (b.position_ms === null) return -1;
    return a.position_ms - b.position_ms;
  });
}

export function NotesPanel({ videoId, notes, currentMs, onSeek, onChange }: Props) {
  const [body, setBody] = useState("");
  const [pinned, setPinned] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<{ id: string; body: string } | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);
  const base = `/videos/${videoId}/notes`;

  async function add(e: React.FormEvent) {
    e.preventDefault();
    const submitted = body;
    if (!submitted.trim()) return;
    setSaving(true);
    try {
      const note = await api<Note>(base, {
        method: "POST",
        body: JSON.stringify({ body: submitted, position_ms: pinned ? Math.floor(currentMs) : null }),
      });
      onChange(sortNotes([...notes, note]));
      setBody((current) => (current === submitted ? "" : current)); // nie kasuj tekstu dopisanego w trakcie
      setError(null);
    } catch {
      setError("Nie udało się zapisać notatki.");
    } finally {
      setSaving(false);
    }
  }

  async function saveEdit() {
    if (!editing?.body.trim()) return;
    try {
      const note = await api<Note>(`${base}/${editing.id}`, {
        method: "PATCH",
        body: JSON.stringify({ body: editing.body }),
      });
      onChange(notes.map((n) => (n.id === note.id ? note : n)));
      setEditing(null);
    } catch {
      setError("Nie udało się zapisać zmian.");
    }
  }

  async function remove(id: string) {
    try {
      await api(`${base}/${id}`, { method: "DELETE" });
      onChange(notes.filter((n) => n.id !== id));
    } catch {
      setError("Nie udało się usunąć notatki.");
    } finally {
      setConfirmDelete(null);
    }
  }

  return (
    <section>
      <h2 className="font-medium">Notatki</h2>
      <form onSubmit={add} className="mt-2 space-y-2">
        <textarea
          value={body}
          onChange={(e) => setBody(e.target.value)}
          maxLength={5000}
          rows={3}
          placeholder="Co warto zapamiętać? np. za późno wychodzę do siatki po lobie"
          className="block w-full rounded-md border border-neutral-300 px-3 py-2 text-sm"
        />
        <div className="flex items-center justify-between gap-2">
          <label className="flex items-center gap-2 text-sm text-neutral-700">
            <input type="checkbox" checked={pinned} onChange={(e) => setPinned(e.target.checked)} />
            Przypnij do momentu {formatPosition(currentMs)}
          </label>
          <button
            type="submit"
            disabled={saving || !body.trim()}
            className="rounded-md bg-emerald-700 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50"
          >
            Dodaj notatkę
          </button>
        </div>
      </form>
      {error && <p className="mt-2 text-sm text-red-600">{error}</p>}

      {notes.length === 0 && <p className="mt-4 text-sm text-neutral-500">Brak notatek do tego nagrania.</p>}
      <ul className="mt-4 space-y-3">
        {notes.map((n) => (
          <li key={n.id} className="rounded-lg border border-neutral-200 bg-white p-3 text-sm">
            <div className="flex items-center justify-between gap-2">
              {n.position_ms !== null ? (
                <button
                  type="button"
                  onClick={() => onSeek(n.position_ms ?? 0)}
                  className="font-mono text-emerald-700 hover:underline"
                >
                  {formatPosition(n.position_ms)}
                </button>
              ) : (
                <span className="text-neutral-500">Całe nagranie</span>
              )}
              <div className="flex gap-3 text-neutral-500">
                <button type="button" onClick={() => setEditing({ id: n.id, body: n.body })}>
                  Edytuj
                </button>
                {confirmDelete === n.id ? (
                  <button type="button" onClick={() => remove(n.id)} className="text-red-600">
                    Na pewno usunąć?
                  </button>
                ) : (
                  <button type="button" onClick={() => setConfirmDelete(n.id)}>
                    Usuń
                  </button>
                )}
              </div>
            </div>
            {editing?.id === n.id ? (
              <div className="mt-2 space-y-2">
                <textarea
                  value={editing.body}
                  onChange={(e) => setEditing({ id: n.id, body: e.target.value })}
                  maxLength={5000}
                  rows={3}
                  className="block w-full rounded-md border border-neutral-300 px-3 py-2"
                />
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={saveEdit}
                    className="rounded-md bg-emerald-700 px-3 py-1 text-white"
                  >
                    Zapisz
                  </button>
                  <button type="button" onClick={() => setEditing(null)} className="px-3 py-1">
                    Anuluj
                  </button>
                </div>
              </div>
            ) : (
              <p className="mt-1 whitespace-pre-wrap">{n.body}</p>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
