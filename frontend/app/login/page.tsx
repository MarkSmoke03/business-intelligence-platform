import type { Metadata } from "next";

import { LoginForm } from "@/app/login/login-form";
import { Logo } from "@/components/layout/logo";
import { Card } from "@/components/ui/card";

export const metadata: Metadata = { title: "Sign in" };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

const DEMO_ACCOUNTS = [
  ["natasha.banda@kafuevalley.example", "Owner — full access"],
  ["joseph.mwale@kafuevalley.example", "Manager — can import data"],
  ["mwila.tembo@kafuevalley.example", "Viewer — read-only"],
] as const;

export default async function LoginPage({ searchParams }: { searchParams: SearchParams }) {
  const params = await searchParams;
  const next = typeof params.next === "string" ? params.next : "/";
  const notice = params.expired ? "Your session has ended. Please sign in again." : null;
  // Shown only when explicitly enabled (local demo). Never enable on a real deployment.
  const showDemo = process.env.SHOW_DEMO_CREDENTIALS === "true";

  return (
    <main className="flex min-h-dvh items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex justify-center">
          <Logo />
        </div>
        <Card className="p-6">
          <h1 className="text-lg font-semibold tracking-tight">Sign in</h1>
          <p className="mt-1 mb-5 text-sm text-muted-foreground">Business operations intelligence for your team.</p>
          <LoginForm next={next} notice={notice} />
        </Card>
        {showDemo ? (
          <Card className="mt-4 p-4 text-xs">
            <p className="font-medium">Demo accounts</p>
            <p className="mt-0.5 text-muted-foreground">
              Password for all: <code className="rounded bg-muted px-1 py-0.5 font-mono text-foreground">ledgerlens-demo</code>
            </p>
            <ul className="mt-2 space-y-1">
              {DEMO_ACCOUNTS.map(([email, role]) => (
                <li key={email}>
                  <code className="font-mono text-foreground">{email}</code>
                  <span className="block text-subtle-foreground">{role}</span>
                </li>
              ))}
            </ul>
          </Card>
        ) : null}
      </div>
    </main>
  );
}
