import "server-only";

import { redirect } from "next/navigation";
import { cache } from "react";

import { ApiError } from "@/lib/api/errors";
import { apiGet } from "@/lib/api/server";
import type { Business, CurrentUser } from "@/types/api";

export type Workspace = { user: CurrentUser; business: Business; businesses: Business[] };

type MeResponse = { user: CurrentUser; business: Business; session_expires_at: string };

/**
 * The signed-in user and their business. Redirects to the sign-in page when the session is
 * missing or no longer valid (expired, revoked, user disabled).
 */
export const getWorkspace = cache(async (): Promise<Workspace> => {
  try {
    const me = await apiGet<MeResponse>("/auth/me");
    return { user: me.user, business: me.business, businesses: [me.business] };
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) redirect("/login?expired=1");
    throw error;
  }
});

export function canWrite(user: CurrentUser): boolean {
  return user.role !== "viewer";
}
