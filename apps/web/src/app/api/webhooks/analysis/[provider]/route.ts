import { InvalidWebhookSignatureError } from "@padel/analysis";
import { schema } from "@padel/db";
import { getDb, getProvider } from "@/server";

/**
 * Webhook zewnętrznej usługi analizy.
 * Zasada: zweryfikuj podpis, zapisz zdarzenie idempotentnie, odpowiedz 200. Cała praca dzieje się w jobie.
 */
export async function POST(req: Request, ctx: { params: Promise<{ provider: string }> }) {
  const { provider: providerName } = await ctx.params;

  let provider: ReturnType<typeof getProvider>;
  try {
    provider = getProvider(providerName);
  } catch {
    return Response.json({ error: "unknown_provider" }, { status: 404 });
  }

  try {
    const event = await provider.verifyWebhook(req);
    await getDb()
      .insert(schema.webhookEvent)
      .values({ provider: provider.name, eventId: event.eventId, payload: event })
      .onConflictDoNothing();
    // TODO(jobs): wyślij zdarzenie do kolejki (Inngest) -> import wyników przez provider.fetchResult().
    return Response.json({ ok: true });
  } catch (err) {
    if (err instanceof InvalidWebhookSignatureError) {
      return Response.json({ error: "invalid_signature" }, { status: 401 });
    }
    if (err instanceof SyntaxError || (err instanceof Error && err.name === "ZodError")) {
      return Response.json({ error: "invalid_payload" }, { status: 400 });
    }
    throw err;
  }
}
