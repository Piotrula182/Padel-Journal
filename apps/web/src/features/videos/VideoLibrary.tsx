"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import {
  ANALYSIS_PENDING,
  ANALYSIS_STATUS_LABEL,
  formatBytes,
  formatDate,
  VIDEO_STATUS_LABEL,
  videoTitle,
} from "./format";
import { QuotaBar } from "./QuotaBar";
import { UploadForm } from "./UploadForm";

// Dane ładujemy po stronie klienta: sesja logowania będzie w ciasteczku domeny API.
export function VideoLibrary() {
  const [videos, setVideos] = useState<Schemas["VideoOut"][] | null>(null);
  const [quota, setQuota] = useState<Schemas["QuotaOut"] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [v, q] = await Promise.all([
        api<Schemas["VideoOut"][]>("/videos"),
        api<Schemas["QuotaOut"]>("/videos/quota"),
      ]);
      setVideos(v);
      setQuota(q);
      setError(null);
    } catch {
      setError("Nie udało się pobrać nagrań. Sprawdź, czy API działa.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  // Odświeżamy listę, dopóki któreś nagranie czeka na wynik analizy.
  const pending = videos?.some((v) => v.analysis_status && ANALYSIS_PENDING.has(v.analysis_status)) ?? false;
  useEffect(() => {
    if (!pending) return;
    const t = setInterval(() => void load(), 15_000);
    return () => clearInterval(t);
  }, [pending, load]);

  async function remove(id: string) {
    await api(`/videos/${id}`, { method: "DELETE" });
    await load();
  }

  return (
    <div className="space-y-6">
      {quota && <QuotaBar quota={quota} />}
      <UploadForm quota={quota} onUploaded={load} />
      {error && <p className="text-sm text-red-600">{error}</p>}

      {videos?.length === 0 && (
        <p className="text-neutral-600">Nie masz jeszcze nagrań. Wgraj pierwszy mecz powyżej.</p>
      )}
      <ul className="divide-y divide-neutral-200 rounded-xl border border-neutral-200 bg-white">
        {videos?.map((v) => (
          <li key={v.id} className="flex items-center justify-between gap-4 p-4">
            <div className="min-w-0">
              {v.status === "uploaded" ? (
                <Link href={`/videos/${v.id}`} className="font-medium hover:underline">
                  {videoTitle(v)}
                </Link>
              ) : (
                <span className="font-medium text-neutral-500">{videoTitle(v)}</span>
              )}
              <p className="mt-0.5 text-sm text-neutral-600">
                {formatDate(v.created_at)} · {formatBytes(v.size_bytes)}
                {v.notes_count > 0 && ` · notatki: ${v.notes_count}`}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-3 text-sm">
              <span className="text-neutral-600">
                {v.status === "uploaded" && v.analysis_status
                  ? ANALYSIS_STATUS_LABEL[v.analysis_status]
                  : VIDEO_STATUS_LABEL[v.status]}
              </span>
              {v.status !== "uploaded" && (
                <button type="button" onClick={() => remove(v.id)} className="text-red-600 hover:underline">
                  Usuń
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
