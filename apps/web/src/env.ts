import { z } from "zod";

const envSchema = z.object({
  DATABASE_URL: z.string().min(1),
  R2_ACCOUNT_ID: z.string().min(1),
  R2_ACCESS_KEY_ID: z.string().min(1),
  R2_SECRET_ACCESS_KEY: z.string().min(1),
  R2_BUCKET: z.string().min(1),
  ANALYSIS_PROVIDER: z.string().default("mock"),
  ANALYSIS_WEBHOOK_SECRET: z.string().min(1),
  APP_URL: z.url(),
});

export type Env = z.infer<typeof envSchema>;

let cached: Env | undefined;

/** Walidowane zmienne środowiskowe. Wołaj w kodzie serwerowym, nie na poziomie modułu. */
export function env(): Env {
  cached ??= envSchema.parse(process.env);
  return cached;
}
