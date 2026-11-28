"use client";

import { CircleAlert } from "lucide-react";
import { useActionState } from "react";

import { login, type LoginState } from "@/app/login/actions";
import { Button } from "@/components/ui/button";

const inputClass =
  "h-10 w-full rounded-md border border-border bg-surface px-3 text-sm shadow-card outline-none placeholder:text-subtle-foreground focus-visible:ring-2 focus-visible:ring-ring";

export function LoginForm({ next, notice }: { next: string; notice: string | null }) {
  const [state, action, pending] = useActionState<LoginState, FormData>(login, { error: null, email: "" });
  const message = state.error ?? notice;

  return (
    <form action={action} className="flex flex-col gap-4">
      <input type="hidden" name="next" value={next} />
      {message ? (
        <p
          role="alert"
          className={`flex items-start gap-2 rounded-md border px-3 py-2 text-sm ${
            state.error ? "border-red-200 bg-red-50 text-negative" : "border-blue-200 bg-blue-50 text-accent"
          }`}
        >
          <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          {message}
        </p>
      ) : null}
      <div>
        <label htmlFor="email" className="mb-1.5 block text-sm font-medium">
          Email
        </label>
        <input
          id="email"
          name="email"
          type="email"
          autoComplete="username"
          required
          defaultValue={state.email}
          className={inputClass}
          placeholder="you@business.co.zm"
        />
      </div>
      <div>
        <label htmlFor="password" className="mb-1.5 block text-sm font-medium">
          Password
        </label>
        <input id="password" name="password" type="password" autoComplete="current-password" required className={inputClass} />
      </div>
      <Button type="submit" variant="primary" className="h-10" disabled={pending}>
        {pending ? "Signing in…" : "Sign in"}
      </Button>
    </form>
  );
}
