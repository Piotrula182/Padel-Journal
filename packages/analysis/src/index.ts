import type { AnalysisProvider } from "./port";
import { createMockProvider } from "./providers/mock";

export * from "./port";
export * from "./schemas";
export { isValidSignature, signPayload } from "./signature";

export interface ProviderConfig {
  webhookSecret: string;
}

/** Fabryka adapterów. Nowy dostawca = nowy plik w ./providers i nowy case tutaj. */
export function getAnalysisProvider(name: string, config: ProviderConfig): AnalysisProvider {
  switch (name) {
    case "mock":
      return createMockProvider(config);
    default:
      throw new Error(`Unknown analysis provider: ${name}`);
  }
}
