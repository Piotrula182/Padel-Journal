import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Padel Journal",
  description: "Dziennik padla: mecze, treningi, nagrania i highlighty.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="pl">
      <body className="min-h-dvh bg-neutral-50 text-neutral-900 antialiased">
        <header className="border-b border-neutral-200 bg-white">
          <nav className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3 text-sm">
            <Link href="/" className="font-semibold">
              Padel Journal
            </Link>
            <Link href="/videos" className="text-neutral-700 hover:text-neutral-900">
              Nagrania
            </Link>
          </nav>
        </header>
        {children}
      </body>
    </html>
  );
}
