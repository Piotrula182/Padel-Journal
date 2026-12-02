import type { Metadata } from "next";
import { VideoLibrary } from "@/features/videos/VideoLibrary";

export const metadata: Metadata = { title: "Nagrania · Padel Journal" };

export default function VideosPage() {
  return (
    <main className="mx-auto max-w-4xl px-4 py-8">
      <h1 className="text-2xl font-semibold">Nagrania</h1>
      <p className="mt-1 text-neutral-600">
        Wgrywaj mecze, oglądaj highlighty z analizy i zapisuj notatki do konkretnych momentów.
      </p>
      <div className="mt-6">
        <VideoLibrary />
      </div>
    </main>
  );
}
