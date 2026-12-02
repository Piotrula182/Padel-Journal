"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError, type Schemas } from "@/lib/api";
import { formatBytes } from "./format";
import { UploadAbortedError, uploadVideo, videoContentType } from "./uploadVideo";

type Props = {
  quota: Schemas["QuotaOut"] | null;
  onUploaded: () => void;
};

const ERRORS: Record<string, string> = {
  storage_quota_exceeded: "Brak miejsca w limicie. Usuń starsze nagranie i spróbuj ponownie.",
  unsupported_type: "To nie wygląda na plik wideo (obsługujemy m.in. MP4, MOV, WebM).",
  upload_incomplete: "Nie wszystkie części pliku dotarły. Spróbuj ponownie.",
  size_mismatch: "Rozmiar wgranego pliku się nie zgadza. Spróbuj ponownie.",
};

export function UploadForm({ quota, onUploaded }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const uploading = progress !== null;

  // Ostrzeżenie przed zamknięciem karty w trakcie wgrywania.
  useEffect(() => {
    if (!uploading) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [uploading]);

  function validate(f: File): string | null {
    if (!videoContentType(f)) return ERRORS.unsupported_type ?? null;
    if (quota && f.size > quota.max_file_bytes) {
      return `Plik jest za duży (maks. ${formatBytes(quota.max_file_bytes)}).`;
    }
    if (quota && quota.used_bytes + f.size > quota.quota_bytes) return ERRORS.storage_quota_exceeded ?? null;
    return null;
  }

  async function start(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    const problem = validate(file);
    if (problem) {
      setError(problem);
      return;
    }
    setError(null);
    setProgress(0);
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      await uploadVideo(file, title.trim() || null, setProgress, controller.signal);
      setFile(null);
      setTitle("");
      onUploaded();
    } catch (err) {
      if (err instanceof UploadAbortedError) setError("Wgrywanie anulowane.");
      else {
        const code = err instanceof ApiError ? err.code : err instanceof Error ? err.message : null;
        setError((code && ERRORS[code]) ?? "Nie udało się wgrać nagrania. Spróbuj ponownie.");
      }
    } finally {
      setProgress(null);
      abortRef.current = null;
    }
  }

  const pct = file && progress !== null ? Math.floor((progress / file.size) * 100) : 0;

  return (
    <form onSubmit={start} className="rounded-xl border border-neutral-200 bg-white p-4 shadow-sm">
      <h2 className="font-medium">Wgraj nagranie meczu</h2>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <label className="text-sm">
          <span className="text-neutral-600">Plik wideo (do 10 GB)</span>
          <input
            type="file"
            accept="video/*"
            disabled={uploading}
            onChange={(e) => {
              const f = e.target.files?.[0] ?? null;
              setFile(f);
              setError(f ? validate(f) : null);
            }}
            className="mt-1 block w-full text-sm file:mr-3 file:rounded-md file:border-0 file:bg-neutral-100 file:px-3 file:py-1.5"
          />
        </label>
        <label className="text-sm">
          <span className="text-neutral-600">Tytuł (opcjonalnie)</span>
          <input
            type="text"
            value={title}
            maxLength={200}
            disabled={uploading}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="np. Liga czwartkowa, półfinał"
            className="mt-1 block w-full rounded-md border border-neutral-300 px-3 py-1.5"
          />
        </label>
      </div>

      {uploading && file && (
        <div className="mt-4">
          <div className="h-2 overflow-hidden rounded-full bg-neutral-200">
            <div className="h-full bg-emerald-600 transition-all" style={{ width: `${pct}%` }} />
          </div>
          <p className="mt-1 text-sm text-neutral-600">
            {pct}% · {formatBytes(progress)} z {formatBytes(file.size)}. Nie zamykaj tej karty.
          </p>
        </div>
      )}
      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

      <div className="mt-4 flex gap-2">
        <button
          type="submit"
          disabled={!file || uploading}
          className="rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {uploading ? "Wgrywanie…" : "Wgraj"}
        </button>
        {uploading && (
          <button
            type="button"
            onClick={() => abortRef.current?.abort()}
            className="rounded-md border border-neutral-300 px-4 py-2 text-sm"
          >
            Anuluj
          </button>
        )}
      </div>
    </form>
  );
}
