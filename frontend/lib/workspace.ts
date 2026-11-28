import "server-only";

import { cookies } from "next/headers";
import { cache } from "react";

import { apiGet } from "@/lib/api/server";
import type { Business } from "@/types/api";

export const BUSINESS_COOKIE = "ll_business";

export type Workspace = { businesses: Business[]; business: Business | null };

/** The businesses available and the one currently selected (via cookie, else the first). */
export const getWorkspace = cache(async (): Promise<Workspace> => {
  const [businesses, cookieStore] = await Promise.all([apiGet<Business[]>("/businesses"), cookies()]);
  const selectedId = cookieStore.get(BUSINESS_COOKIE)?.value;
  const business = businesses.find((b) => b.id === selectedId) ?? businesses[0] ?? null;
  return { businesses, business };
});
