import type { Metadata } from "next";
import { Page } from "@/components/Page";
import { VideoLibrary } from "@/features/videos/VideoLibrary";

export const metadata: Metadata = { title: "Nagrania · Padel Journal" };

export default function VideosPage() {
  return (
    <Page
      title="Nagrania"
      lead="Wgrywaj mecze, oglądaj highlighty z analizy i zapisuj notatki do konkretnych momentów."
    >
      <VideoLibrary />
    </Page>
  );
}
