"use server";

import { cookies } from "next/headers";

import { BUSINESS_COOKIE } from "@/lib/workspace";

export async function selectBusiness(businessId: string): Promise<void> {
  const store = await cookies();
  store.set(BUSINESS_COOKIE, businessId, {
    path: "/",
    sameSite: "lax",
    httpOnly: true,
    maxAge: 60 * 60 * 24 * 365,
  });
}
