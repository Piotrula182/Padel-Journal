import { randomUUID } from "node:crypto";
import { type AnalysisProvider, InvalidWebhookSignatureError } from "../port";
import { analysisResultSchema, webhookEventSchema } from "../schemas";
import { isValidSignature } from "../signature";

/**
 * Adapter na czas developmentu: niczego nie wysyła, zwraca przykładowe highlighty.
 * Webhook symulujesz ręcznie (POST z nagłówkiem x-signature = HMAC treści).
 */
export function createMockProvider(opts: { webhookSecret: string }): AnalysisProvider {
  return {
    name: "mock",
    version: "1",
    async submit() {
      return { externalId: `mock_${randomUUID()}` };
    },
    async getStatus() {
      return "completed";
    },
    async verifyWebhook(req) {
      const body = await req.text();
      if (!isValidSignature(opts.webhookSecret, body, req.headers.get("x-signature"))) {
        throw new InvalidWebhookSignatureError();
      }
      return webhookEventSchema.parse(JSON.parse(body));
    },
    async fetchResult(externalId) {
      return analysisResultSchema.parse({
        highlights: [
          { startMs: 61_000, endMs: 75_500, type: "rally", score: 0.82 },
          { startMs: 312_000, endMs: 319_000, type: "smash", score: 0.91 },
          { startMs: 1_204_000, endMs: 1_212_000, type: "winner", score: 0.77 },
        ],
        stats: { schemaVersion: 1, data: { rallies: 84, longestRallyShots: 23 } },
        raw: { externalId, source: "mock" },
      });
    },
  };
}
