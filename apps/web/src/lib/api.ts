/**
 * Klient backendu FastAPI. Typy odpowiedzi generujemy z OpenAPI: `pnpm --filter @padel/web api:types`
 * (API musi działać lokalnie), wynik trafia do src/lib/api-types.ts.
 */
import type { components } from "./api-types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Schemas = components["schemas"];

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly detail: unknown,
  ) {
    super(`API error ${status}`);
    this.name = "ApiError";
  }

  /** Kod błędu z pola `detail` (np. "storage_quota_exceeded"), jeśli API go zwróciło. */
  get code(): string | null {
    if (this.detail && typeof this.detail === "object" && "detail" in this.detail) {
      const d = (this.detail as { detail: unknown }).detail;
      return typeof d === "string" ? d : null;
    }
    return null;
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    credentials: "include", // sesja logowania w ciasteczku (moduł auth)
    headers: { "content-type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    throw new ApiError(res.status, await res.json().catch(() => null));
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}
