"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Start" },
  { href: "/videos", label: "Nagrania" },
  { href: "/results", label: "Wyniki" },
  { href: "/strava", label: "Strava" },
];

export function NavLinks() {
  const pathname = usePathname();
  return (
    <div className="flex gap-1 overflow-x-auto">
      {LINKS.map((l) => {
        const active = l.href === "/" ? pathname === "/" : pathname.startsWith(l.href);
        return (
          <Link
            key={l.href}
            href={l.href}
            aria-current={active ? "page" : undefined}
            className={`rounded-lg px-3 py-1.5 ${active ? "bg-raised text-fg" : "text-muted hover:text-fg"}`}
          >
            {l.label}
          </Link>
        );
      })}
    </div>
  );
}
