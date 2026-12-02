import type { Metadata } from "next";
import { Page } from "@/components/Page";
import { StravaDashboard } from "@/features/strava/StravaDashboard";

export const metadata: Metadata = { title: "Strava · Padel Journal" };

type Props = { searchParams: Promise<{ year?: string; status?: string }> };

export default async function StravaPage({ searchParams }: Props) {
  const { year, status } = await searchParams;
  const parsedYear = year && /^\d{4}$/.test(year) ? Number(year) : undefined;
  return (
    <Page title="Gry ze Stravy">
      <StravaDashboard year={parsedYear} status={status} />
    </Page>
  );
}
