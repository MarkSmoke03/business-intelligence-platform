import "server-only";

import { cookies } from "next/headers";

/** httpOnly cookie holding the API session token. JavaScript in the browser can't read it. */
export const SESSION_COOKIE = "ll_session";

export async function getSessionToken(): Promise<string | undefined> {
  return (await cookies()).get(SESSION_COOKIE)?.value;
}

export async function setSessionCookie(token: string, expiresAt: string): Promise<void> {
  (await cookies()).set(SESSION_COOKIE, token, {
    httpOnly: true,
    // Lax: sent on normal navigation, not on cross-site POSTs, which blocks CSRF attacks.
    sameSite: "lax",
    // Set SESSION_COOKIE_SECURE=true when serving over HTTPS (any real deployment).
    secure: process.env.SESSION_COOKIE_SECURE === "true",
    path: "/",
    expires: new Date(expiresAt),
  });
}

export async function clearSessionCookie(): Promise<void> {
  (await cookies()).delete(SESSION_COOKIE);
}
