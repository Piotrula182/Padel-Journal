import type { ReactNode } from "react";

/** Wspólny układ strony: ta sama szerokość i nagłówek we wszystkich zakładkach. */
export function Page({ title, lead, children }: { title: string; lead?: string; children: ReactNode }) {
  return (
    <main className="mx-auto max-w-5xl px-4 py-8">
      <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
      {lead ? <p className="mt-1 text-sm text-muted">{lead}</p> : null}
      <div className="mt-6">{children}</div>
    </main>
  );
}
