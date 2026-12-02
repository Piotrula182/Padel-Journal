import type { Metadata } from "next";
import { StravaDashboard } from "@/features/strava/StravaDashboard";

export const metadata: Metadata = { title: "Strava – Padel Journal" };

type Props = { searchParams: Promise<{ year?: string; status?: string }> };

export default async function StravaPage({ searchParams }: Props) {
  const { year, status } = await searchParams;
  const parsedYear = year && /^\d{4}$/.test(year) ? Number(year) : undefined;
  return (
    <main className="mx-auto max-w-4xl px-4 py-10">
      <h1 className="text-2xl font-semibold">Gry ze Stravy</h1>
      <div className="mt-6">
        <StravaDashboard year={parsedYear} status={status} />
      </div>
    </main>
  );
}
