/**
 * Where to send the user after signing in. Only same-site paths are allowed, so a crafted
 * link like /login?next=https://evil.example can't bounce users to another site
 * (an "open redirect").
 */
export function safeNextPath(value: unknown): string {
  if (typeof value !== "string") return "/";
  const isLocalPath = value.startsWith("/") && !value.startsWith("//") && !value.startsWith("/\\");
  return isLocalPath && !value.startsWith("/login") ? value : "/";
}
