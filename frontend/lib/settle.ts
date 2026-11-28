import { unstable_rethrow } from "next/navigation";

import { ApiError } from "@/lib/api/errors";

export type Settled<T> = { ok: true; data: T } | { ok: false; error: ApiError };

/** Await a request and capture failure as a value, so one failing panel doesn't break the page. */
export async function settle<T>(promise: Promise<T>): Promise<Settled<T>> {
  try {
    return { ok: true, data: await promise };
  } catch (error) {
    unstable_rethrow(error); // never swallow Next.js internal errors (redirect, notFound, dynamic bailout)
    if (error instanceof ApiError) return { ok: false, error };
    const message = error instanceof Error ? error.message : "Unexpected error";
    return { ok: false, error: new ApiError(message, "unexpected", 0) };
  }
}
