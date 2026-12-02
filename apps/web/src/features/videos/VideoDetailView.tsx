"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api, type Schemas } from "@/lib/api";
import { AnalysisPanel } from "./AnalysisPanel";
import { ANALYSIS_PENDING, formatBytes, formatDate, videoTitle } from "./format";
import { NotesPanel } from "./NotesPanel";

const POLL_MS = 15_000;

export function VideoDetailView({ videoId }: { videoId: string }) {
  const router = useRouter();
  const videoRef = useRef<HTMLVideoElement>(null);
  const [video, setVideo] = useState<Schemas["VideoDetail"] | null>(null);
  // Link do odtwarzania trzymamy osobno: odświeżanie statusu analizy nie może przerywać filmu.
  const [playbackUrl, setPlaybackUrl] = useState<string | null>(null);
  const [notes, setNotes] = useState<Schemas["NoteOut"][]>([]);
  const [currentMs, setCurrentMs] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [titleDraft, setTitleDraft] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const load = useCallback(
    async (opts: { refreshPlayback: boolean }) => {
      try {
        const v = await api<Schemas["VideoDetail"]>(`/videos/${videoId}`);
        setVideo(v);
        if (opts.refreshPlayback) {
          setPlaybackUrl(v.playback_url);
          setNotes(v.notes);
        }
      } catch (e) {
        setError(
          e instanceof ApiError && e.status === 404
            ? "Nie ma takiego nagrania."
            : "Nie udało się pobrać nagrania.",
        );
      }
    },
    [videoId],
  );

  useEffect(() => {
    void load({ refreshPlayback: true });
  }, [load]);

  const pending = video?.analysis ? ANALYSIS_PENDING.has(video.analysis.status) : false;
  useEffect(() => {
    if (!pending) return;
    const t = setInterval(() => void load({ refreshPlayback: false }), POLL_MS);
    return () => clearInterval(t);
  }, [pending, load]);

  function seek(ms: number) {
    const el = videoRef.current;
    if (!el) return;
    el.currentTime = ms / 1000;
    void el.play();
  }

  // Presigned link wygasa po ~1 h: przy błędzie odtwarzania pobieramy nowy i wracamy do tego samego miejsca.
  async function onPlaybackError() {
    const at = videoRef.current?.currentTime ?? 0;
    const v = await api<Schemas["VideoDetail"]>(`/videos/${videoId}`).catch(() => null);
    if (v?.playback_url && v.playback_url !== playbackUrl) {
      setPlaybackUrl(v.playback_url);
      requestAnimationFrame(() => {
        if (videoRef.current) videoRef.current.currentTime = at;
      });
    }
  }

  async function saveTitle() {
    if (titleDraft === null || !video) return;
    const updated = await api<Schemas["VideoOut"]>(`/videos/${videoId}`, {
      method: "PATCH",
      body: JSON.stringify({ title: titleDraft.trim() || null }),
    });
    setVideo({ ...video, title: updated.title });
    setTitleDraft(null);
  }

  async function remove() {
    await api(`/videos/${videoId}`, { method: "DELETE" });
    router.push("/videos");
  }

  if (error) {
    return (
      <div>
        <p className="text-red-600">{error}</p>
        <Link href="/videos" className="mt-2 inline-block text-sm hover:underline">
          ← Wróć do nagrań
        </Link>
      </div>
    );
  }
  if (!video) return <p className="text-neutral-500">Ładowanie…</p>;

  return (
    <div className="space-y-6">
      <div>
        <Link href="/videos" className="text-sm text-neutral-600 hover:underline">
          ← Nagrania
        </Link>
        {titleDraft === null ? (
          <div className="mt-1 flex items-baseline gap-3">
            <h1 className="text-2xl font-semibold">{videoTitle(video)}</h1>
            <button
              type="button"
              onClick={() => setTitleDraft(video.title ?? "")}
              className="text-sm text-neutral-500 hover:underline"
            >
              Zmień nazwę
            </button>
          </div>
        ) : (
          <div className="mt-1 flex gap-2">
            <input
              value={titleDraft}
              maxLength={200}
              onChange={(e) => setTitleDraft(e.target.value)}
              className="rounded-md border border-neutral-300 px-3 py-1.5"
            />
            <button type="button" onClick={saveTitle} className="rounded-md bg-emerald-700 px-3 text-white">
              Zapisz
            </button>
            <button type="button" onClick={() => setTitleDraft(null)} className="px-3">
              Anuluj
            </button>
          </div>
        )}
        <p className="mt-1 text-sm text-neutral-600">
          {formatDate(video.created_at)} · {formatBytes(video.size_bytes)}
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <div className="space-y-6">
          {playbackUrl ? (
            // biome-ignore lint/a11y/useMediaCaption: nagrania meczów nie mają napisów
            <video
              ref={videoRef}
              src={playbackUrl}
              controls
              preload="metadata"
              onTimeUpdate={(e) => setCurrentMs(e.currentTarget.currentTime * 1000)}
              onError={onPlaybackError}
              className="aspect-video w-full rounded-xl bg-black"
            />
          ) : (
            <p className="text-neutral-500">Nagranie nie jest jeszcze dostępne do odtwarzania.</p>
          )}
          <section>
            <h2 className="mb-2 font-medium">Analiza</h2>
            <AnalysisPanel analysis={video.analysis} onSeek={seek} />
          </section>
        </div>
        <NotesPanel videoId={videoId} notes={notes} currentMs={currentMs} onSeek={seek} onChange={setNotes} />
      </div>

      <div className="border-t border-neutral-200 pt-4 text-sm">
        {confirmDelete ? (
          <span className="flex items-center gap-3">
            Usunąć nagranie razem z notatkami i analizą? Tego nie da się cofnąć.
            <button type="button" onClick={remove} className="font-medium text-red-600">
              Usuń na zawsze
            </button>
            <button type="button" onClick={() => setConfirmDelete(false)}>
              Anuluj
            </button>
          </span>
        ) : (
          <button
            type="button"
            onClick={() => setConfirmDelete(true)}
            className="text-red-600 hover:underline"
          >
            Usuń nagranie
          </button>
        )}
      </div>
    </div>
  );
}
