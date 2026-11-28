import { NextResponse, type NextRequest } from "next/server";

/**
 * Fast first gate: no session cookie → straight to the sign-in page.
 * This only checks that a cookie exists. Whether the session is actually valid is decided by
 * the API on every request (the app layout redirects to /login when the API says 401).
 */
export function proxy(request: NextRequest) {
  if (request.cookies.has("ll_session")) return NextResponse.next();
  const url = request.nextUrl.clone();
  const next = `${request.nextUrl.pathname}${request.nextUrl.search}`;
  url.pathname = "/login";
  url.search = next === "/" ? "" : `?next=${encodeURIComponent(next)}`;
  return NextResponse.redirect(url);
}

export const config = {
  // Everything except the sign-in page, API pass-through and static assets.
  matcher: ["/((?!login|api/backend|_next/static|_next/image|favicon.ico).*)"],
};
