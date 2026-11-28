/**
 * Browser-side API calls. They go to /api/backend/*, which Next.js rewrites to the
 * FastAPI server (see next.config.ts), so the browser only ever talks to one origin.
 */

import { ApiError, toApiError } from "@/lib/api/errors";

const BASE = "/api/backend/v1";

async function send<T>(path: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, init);
  } catch {
    throw new ApiError("Network error — could not reach the server.", "network_error", 0);
  }
  if (!response.ok) throw await toApiError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const apiClient = {
  get: <T>(path: string) => send<T>(path, { headers: { accept: "application/json" } }),
  postJson: <T>(path: string, body: unknown) =>
    send<T>(path, {
      method: "POST",
      headers: { "content-type": "application/json", accept: "application/json" },
      body: JSON.stringify(body),
    }),
  patchJson: <T>(path: string, body: unknown) =>
    send<T>(path, {
      method: "PATCH",
      headers: { "content-type": "application/json", accept: "application/json" },
      body: JSON.stringify(body),
    }),
  upload: <T>(path: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return send<T>(path, { method: "POST", body: form });
  },
  delete: (path: string) => send<void>(path, { method: "DELETE" }),
};
