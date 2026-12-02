import type { AnalysisResult, ProviderStatus, WebhookEvent } from "./schemas";

export interface SubmitInput {
  /** Nasz ID joba (analysis_job.id), przekazywany usłudze jako referencja. */
  jobId: string;
  /** Presigned GET do oryginału w R2, ważny wystarczająco długo (np. 24 h). */
  videoUrl: string;
  /** Adres naszego webhooka: /api/webhooks/analysis/{provider}. */
  callbackUrl: string;
  options?: { highlights?: boolean; stats?: boolean };
}

/**
 * Kontrakt z zewnętrzną usługą analizy wideo.
 * Cały kod konkretnej usługi żyje wyłącznie w ./providers/<nazwa>.ts.
 */
export interface AnalysisProvider {
  readonly name: string;
  readonly version: string;
  submit(input: SubmitInput): Promise<{ externalId: string }>;
  /** Fallback, gdy webhook nie dotrze. */
  getStatus(externalId: string): Promise<ProviderStatus>;
  /** Weryfikuje podpis i zwraca znormalizowane zdarzenie. Rzuca błąd przy złym podpisie. */
  verifyWebhook(req: Request): Promise<WebhookEvent>;
  /** Pobiera wynik i mapuje go na nasz format (walidowany Zodem). */
  fetchResult(externalId: string): Promise<AnalysisResult>;
}

export class InvalidWebhookSignatureError extends Error {
  constructor() {
    super("Invalid webhook signature");
    this.name = "InvalidWebhookSignatureError";
  }
}
