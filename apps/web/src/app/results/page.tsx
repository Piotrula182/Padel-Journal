import type { Metadata } from "next";
import { Page } from "@/components/Page";
import { ResultsView } from "@/features/results/ResultsView";

export const metadata: Metadata = { title: "Wyniki i składy · Padel Journal" };

export default function ResultsPage() {
  return (
    <Page
      title="Wyniki i składy"
      lead="Zapisuj wyniki meczów i americano. Statystyki liczymy wyłącznie z Twoich danych."
    >
      <ResultsView />
    </Page>
  );
}
