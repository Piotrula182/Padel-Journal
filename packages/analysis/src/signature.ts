import { createHmac, timingSafeEqual } from "node:crypto";

/** HMAC-SHA256 (hex) treści żądania. Wspólny helper dla adapterów, które podpisują webhooki w ten sposób. */
export function signPayload(secret: string, body: string): string {
  return createHmac("sha256", secret).update(body).digest("hex");
}

export function isValidSignature(secret: string, body: string, signature: string | null): boolean {
  if (!signature) return false;
  const expected = Buffer.from(signPayload(secret, body), "hex");
  const given = Buffer.from(signature, "hex");
  return expected.length === given.length && timingSafeEqual(expected, given);
}
