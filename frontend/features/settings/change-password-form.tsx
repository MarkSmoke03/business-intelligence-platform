"use client";

import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";

const fieldClass =
  "h-9 w-full max-w-sm rounded-md border border-border bg-surface px-3 text-sm shadow-card outline-none focus-visible:ring-2 focus-visible:ring-ring";

export function ChangePasswordForm() {
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    if (form.get("new_password") !== form.get("confirm_password")) {
      setMessage({ ok: false, text: "The new passwords don't match." });
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      await apiClient.postJson("/auth/change-password", {
        current_password: form.get("current_password"),
        new_password: form.get("new_password"),
      });
      formElement.reset();
      setMessage({ ok: true, text: "Password changed. Your other sessions have been signed out." });
    } catch (e) {
      setMessage({ ok: false, text: errorMessage(e) });
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <label className="grid gap-1.5 text-sm">
        <span className="text-muted-foreground">Current password</span>
        <input name="current_password" type="password" autoComplete="current-password" required className={fieldClass} />
      </label>
      <label className="grid gap-1.5 text-sm">
        <span className="text-muted-foreground">New password (at least 10 characters)</span>
        <input name="new_password" type="password" autoComplete="new-password" required minLength={10} className={fieldClass} />
      </label>
      <label className="grid gap-1.5 text-sm">
        <span className="text-muted-foreground">Confirm new password</span>
        <input name="confirm_password" type="password" autoComplete="new-password" required minLength={10} className={fieldClass} />
      </label>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" variant="primary" disabled={saving}>
          {saving ? "Changing…" : "Change password"}
        </Button>
        {message ? (
          <p role="status" className={`text-sm ${message.ok ? "text-positive" : "text-negative"}`}>
            {message.text}
          </p>
        ) : null}
      </div>
    </form>
  );
}
