import { Page } from "@/components/Page";
import { HomeDashboard } from "@/features/home/HomeDashboard";

export default function HomePage() {
  return (
    <Page title="Start" lead="Twoje mecze, nagrania i gry ze Stravy w jednym miejscu.">
      <HomeDashboard />
    </Page>
  );
}
