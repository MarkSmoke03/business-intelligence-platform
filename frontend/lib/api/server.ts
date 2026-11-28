import "server-only";

import { unstable_rethrow } from "next/navigation";
import { cache } from "react";

import { ApiError, toApiError } from "@/lib/api/errors";
import { getSessionToken } from "@/lib/session";

export const API_URL = process.env.API_URL ?? "http://localhost:8000";

type QueryValue = string | number | undefined | null;

function buildUrl(path: string, query?: Record<string, QueryValue>): string {
  const url = new URL(`/api/v1${path}`, API_URL);
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, String(value));
  }
  return url.toString();
}

async function request<T>(url: string): Promise<T> {
  const token = await getSessionToken();
  const headers: Record<string, string> = { accept: "application/json" };
  if (token) headers.authorization = `Bearer ${token}`;
  let response: Response;
  try {
    // Business data changes; never serve it from Next's data cache.
    response = await fetch(url, { cache: "no-store", headers });
  } catch (error) {
    // Let Next.js's own control-flow errors (dynamic rendering, redirects) pass through.
    unstable_rethrow(error);
    throw new ApiError(
      `Could not reach the LedgerLens API at ${API_URL}. Is the backend running?`,
      "api_unreachable",
      0,
    );
  }
  if (!response.ok) throw await toApiError(response);
  return (await response.json()) as T;
}

/**
 * GET a JSON resource from the API (server components only).
 * Wrapped in React `cache` so identical requests within one render are made once.
 */
const cachedGet = cache((url: string) => request<unknown>(url));

export function apiGet<T>(path: string, query?: Record<string, QueryValue>): Promise<T> {
  return cachedGet(buildUrl(path, query)) as Promise<T>;
}
