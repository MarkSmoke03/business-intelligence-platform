"use client";

import { Search } from "lucide-react";
import { useState, type FormEvent } from "react";

import { useSearchParamUpdater } from "@/hooks/use-search-param-updater";

const STATUSES = [
  ["", "All statuses"],
  ["paid", "Paid"],
  ["partially_paid", "Part-paid"],
  ["unpaid", "Awaiting payment"],
  ["overdue", "Overdue"],
  ["cancelled", "Cancelled"],
] as const;

const controlClass =
  "h-8 rounded-md border border-border bg-surface px-2.5 text-sm shadow-card outline-none focus-visible:ring-2 focus-visible:ring-ring";

export function TransactionFilters() {
  const { update, pending, searchParams } = useSearchParamUpdater();
  const [q, setQ] = useState(searchParams.get("q") ?? "");

  function submit(event: FormEvent) {
    event.preventDefault();
    update({ q: q.trim() || null, page: null });
  }

  return (
    <form onSubmit={submit} className={`flex flex-wrap items-center gap-2 ${pending ? "opacity-70" : ""}`} role="search">
      <label className="relative">
        <span className="sr-only">Search sale number or customer</span>
        <Search className="pointer-events-none absolute top-2 left-2.5 size-4 text-subtle-foreground" aria-hidden="true" />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Sale no. or customer"
          className={`${controlClass} w-52 pl-8`}
        />
      </label>
      <select
        aria-label="Payment status"
        className={controlClass}
        value={searchParams.get("status") ?? ""}
        onChange={(e) => update({ status: e.target.value || null, page: null })}
      >
        {STATUSES.map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </select>
    </form>
  );
}
