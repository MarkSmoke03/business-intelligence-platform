"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";
import type { Business } from "@/types/api";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const fieldClass =
  "h-9 w-full rounded-md border border-border bg-surface px-3 text-sm shadow-card outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:bg-surface-muted disabled:text-muted-foreground";

function Field({ label, children, hint }: { label: string; children: React.ReactNode; hint?: string }) {
  return (
    <label className="grid gap-1.5 sm:grid-cols-3 sm:items-center sm:gap-4">
      <span className="text-sm text-muted-foreground">{label}</span>
      <span className="sm:col-span-2">
        {children}
        {hint ? <span className="mt-1 block text-xs text-subtle-foreground">{hint}</span> : null}
      </span>
    </label>
  );
}

export function BusinessProfileForm({ business, editable }: { business: Business; editable: boolean }) {
  const router = useRouter();
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setSaving(true);
    setMessage(null);
    try {
      await apiClient.patchJson(`/businesses/${business.id}`, {
        name: form.get("name"),
        industry: form.get("industry"),
        city: form.get("city"),
        date_format: form.get("date_format"),
        fiscal_year_start_month: Number(form.get("fiscal_year_start_month")),
      });
      setMessage({ ok: true, text: "Saved." });
      router.refresh();
    } catch (e) {
      setMessage({ ok: false, text: errorMessage(e) });
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <fieldset disabled={!editable || saving} className="flex flex-col gap-4">
        <Field label="Business name">
          <input name="name" defaultValue={business.name} required minLength={2} maxLength={200} className={fieldClass} />
        </Field>
        <Field label="Industry">
          <input name="industry" defaultValue={business.industry} required minLength={2} maxLength={100} className={fieldClass} />
        </Field>
        <Field label="Head office (city)">
          <input name="city" defaultValue={business.city} required minLength={2} maxLength={100} className={fieldClass} />
        </Field>
        <Field label="Date format" hint="Used when reading dates in imported files.">
          <select name="date_format" defaultValue={business.date_format} className={fieldClass}>
            <option value="DD/MM/YYYY">DD/MM/YYYY (27/11/2026)</option>
            <option value="MM/DD/YYYY">MM/DD/YYYY (11/27/2026)</option>
            <option value="YYYY-MM-DD">YYYY-MM-DD (2026-11-27)</option>
          </select>
        </Field>
        <Field label="Financial year starts">
          <select name="fiscal_year_start_month" defaultValue={business.fiscal_year_start_month} className={fieldClass}>
            {MONTHS.map((m, i) => (
              <option key={m} value={i + 1}>
                {m}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Currency · time zone" hint="Fixed for now: changing them would require converting existing records.">
          <input value={`${business.currency_code} (Kwacha) · ${business.timezone}`} disabled className={fieldClass} readOnly />
        </Field>
      </fieldset>
      {editable ? (
        <div className="flex items-center gap-3">
          <Button type="submit" variant="primary" disabled={saving}>
            {saving ? "Saving…" : "Save changes"}
          </Button>
          {message ? (
            <p role="status" className={`text-sm ${message.ok ? "text-positive" : "text-negative"}`}>
              {message.text}
            </p>
          ) : null}
        </div>
      ) : (
        <p className="text-xs text-muted-foreground">Only the business owner can change these settings.</p>
      )}
    </form>
  );
}
