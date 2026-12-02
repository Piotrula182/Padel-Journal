import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import { NavLinks } from "@/components/NavLinks";
import "./globals.css";

export const metadata: Metadata = {
  title: "Padel Journal",
  description: "Dziennik padla: mecze, treningi, nagrania i highlighty.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="pl">
      <body className="min-h-dvh bg-bg text-fg antialiased">
        <header className="sticky top-0 z-20 border-b bg-surface/90 backdrop-blur">
          <nav className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 text-sm">
            <Link href="/" className="flex items-center gap-2 font-semibold">
              <span aria-hidden="true" className="size-3 rounded-full bg-accent" />
              Padel Journal
            </Link>
            <NavLinks />
          </nav>
        </header>
        {children}
      </body>
    </html>
  );
}
