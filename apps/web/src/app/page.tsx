import Link from "next/link";

export default function HomePage() {
  return (
    <main className="mx-auto max-w-2xl px-4 py-16">
      <h1 className="text-3xl font-semibold">Padel Journal</h1>
      <p className="mt-4 text-neutral-600">
        Dziennik padla: zapisuj mecze i treningi, wgrywaj nagrania i oglądaj najlepsze akcje.
      </p>
      <nav className="mt-8">
        <Link href="/strava" className="font-medium underline">
          Gry ze Stravy
        </Link>
      </nav>
    </main>
  );
}
