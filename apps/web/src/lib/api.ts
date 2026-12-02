/**
 * Klient backendu FastAPI. Typy odpowiedzi generujemy z OpenAPI: `pnpm --filter @padel/web api:types`
 * (API musi działać lokalnie), wynik trafia do src/lib/api-types.ts.
 */
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly detail: unknown,
  ) {
    super(`API error ${status}`);
    this.name = "ApiError";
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
