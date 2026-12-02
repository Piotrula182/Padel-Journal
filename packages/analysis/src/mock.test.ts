import { describe, expect, it } from "vitest";
import { getAnalysisProvider, InvalidWebhookSignatureError, signPayload } from "./index";

const secret = "test-secret";
const provider = getAnalysisProvider("mock", { webhookSecret: secret });

function webhook(body: string, signature: string) {
  return new Request("http://localhost/api/webhooks/analysis/mock", {
    method: "POST",
    body,
    headers: { "x-signature": signature },
  });
}

describe("mock analysis provider", () => {
  it("returns highlights in our schema", async () => {
    const { externalId } = await provider.submit({
      jobId: "job_1",
      videoUrl: "https://example.com/v.mp4",
      callbackUrl: "https://example.com/cb",
    });
    const result = await provider.fetchResult(externalId);
    expect(result.highlights.length).toBeGreaterThan(0);
    for (const h of result.highlights) expect(h.endMs).toBeGreaterThan(h.startMs);
  });

  it("accepts a correctly signed webhook", async () => {
    const body = JSON.stringify({ eventId: "evt_1", externalId: "mock_1", status: "completed" });
    const event = await provider.verifyWebhook(webhook(body, signPayload(secret, body)));
    expect(event).toEqual({ eventId: "evt_1", externalId: "mock_1", status: "completed" });
  });

  it("rejects a webhook with a wrong signature", async () => {
    const body = JSON.stringify({ eventId: "evt_1", externalId: "mock_1", status: "completed" });
    await expect(provider.verifyWebhook(webhook(body, signPayload("other", body)))).rejects.toBeInstanceOf(
      InvalidWebhookSignatureError,
    );
  });

  it("throws on unknown provider", () => {
    expect(() => getAnalysisProvider("nope", { webhookSecret: secret })).toThrow();
  });
});
