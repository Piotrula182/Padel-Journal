import { z } from "zod";

/** Typ momentu wykrytego przez usługę analizy. Rozszerzaj ostrożnie: wartości trafiają do bazy. */
export const highlightType = z.enum(["winner", "rally", "smash", "volley", "lob", "error", "other"]);
export type HighlightType = z.infer<typeof highlightType>;

export const highlightSchema = z
  .object({
    startMs: z.number().int().nonnegative(),
    endMs: z.number().int().positive(),
    type: highlightType,
    /** Ocena "atrakcyjności" 0–1, jeśli usługa ją zwraca. */
    score: z.number().min(0).max(1).optional(),
    /** URL gotowego klipu po stronie usługi (kopiujemy go do własnego storage). */
    clipUrl: z.url().optional(),
  })
  .refine((h) => h.endMs > h.startMs, { message: "endMs must be greater than startMs" });
export type Highlight = z.infer<typeof highlightSchema>;

/** Nasz, niezależny od dostawcy format wyniku analizy. */
export const analysisResultSchema = z.object({
  highlights: z.array(highlightSchema),
  stats: z.object({
    schemaVersion: z.number().int().positive(),
    data: z.record(z.string(), z.unknown()),
  }),
  /** Surowa odpowiedź usługi, do debugowania i ponownego mapowania. */
  raw: z.unknown(),
});
export type AnalysisResult = z.infer<typeof analysisResultSchema>;

export const providerStatus = z.enum(["submitted", "processing", "completed", "failed"]);
export type ProviderStatus = z.infer<typeof providerStatus>;

export const webhookEventSchema = z.object({
  /** Unikalny ID zdarzenia po stronie usługi; używany do idempotencji (tabela webhook_event). */
  eventId: z.string().min(1),
  externalId: z.string().min(1),
  status: providerStatus,
  error: z.string().optional(),
});
export type WebhookEvent = z.infer<typeof webhookEventSchema>;
