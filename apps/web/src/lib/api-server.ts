import { cookies } from "next/headers";
import { ApiError } from "./api";

const API_URL = process.env.API_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/**
 * Wywołanie API z Server Component: przekazuje ciasteczka przeglądarki (sesja logowania),
 * bo fetch po stronie serwera Next.js sam ich nie wysyła.
 */
export async function apiServer<T>(path: string): Promise<T> {
  const cookieHeader = (await cookies()).toString();
  const res = await fetch(`${API_URL}${path}`, {
    headers: cookieHeader ? { cookie: cookieHeader } : {},
    cache: "no-store",
  });
  if (!res.ok) {
    throw new ApiError(res.status, await res.json().catch(() => null));
  }
  return (await res.json()) as T;
}
