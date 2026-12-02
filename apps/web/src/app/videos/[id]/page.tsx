import type { Metadata } from "next";
import { VideoDetailView } from "@/features/videos/VideoDetailView";

export const metadata: Metadata = { title: "Nagranie · Padel Journal" };

export default async function VideoPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <main className="mx-auto max-w-5xl px-4 py-8">
      <VideoDetailView videoId={id} />
    </main>
  );
}
