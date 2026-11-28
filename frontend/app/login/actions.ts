"use server";

import { redirect } from "next/navigation";

import { isApiErrorBody } from "@/lib/api/errors";
import { API_URL } from "@/lib/api/server";
import { clearSessionCookie, getSessionToken, setSessionCookie } from "@/lib/session";

export type LoginState = { error: string | null; email: string };

/** Only allow redirects to paths on this site (prevents open-redirect abuse of ?next=). */
function safeNext(value: FormDataEntryValue | null): string {
  const next = typeof value === "string" ? value : "/";
  return next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/login") ? next : "/";
}

export async function login(_: LoginState, form: FormData): Promise<LoginState> {
  const email = String(form.get("email") ?? "").trim();
  const password = String(form.get("password") ?? "");
  if (!email || !password) return { error: "Enter your email and password.", email };

  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/v1/auth/login`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ email, password }),
      cache: "no-store",
    });
  } catch {
    return { error: `Can't reach the LedgerLens API at ${API_URL}. Is the backend running?`, email };
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    return { error: isApiErrorBody(body) ? body.error.message : "Sign-in failed. Please try again.", email };
  }
  const { token, expires_at } = body as { token: string; expires_at: string };
  await setSessionCookie(token, expires_at);
  redirect(safeNext(form.get("next")));
}

export async function logout(): Promise<void> {
  const token = await getSessionToken();
  if (token) {
    // Revoke server-side too, so the token is useless even if it was copied.
    await fetch(`${API_URL}/api/v1/auth/logout`, {
      method: "POST",
      headers: { authorization: `Bearer ${token}` },
      cache: "no-store",
    }).catch(() => undefined);
  }
  await clearSessionCookie();
  redirect("/login");
}
