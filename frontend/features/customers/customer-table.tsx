"use client";

import { Search } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ChangeIndicator, sentimentFor } from "@/features/dashboard/components/change-indicator";
import { formatCompactCurrency, formatDateNumeric, formatInteger, formatPercent, titleCase, toNumber } from "@/lib/format";
import type { CustomerRow, CustomerType } from "@/types/api";

type SortKey = "revenue" | "outstanding" | "overdue" | "days_to_pay" | "name";
const SORTS: [SortKey, string][] = [
  ["revenue", "Revenue"],
  ["overdue", "Overdue"],
  ["outstanding", "Outstanding"],
  ["days_to_pay", "Slowest payers"],
  ["name", "Name"],
];
const TYPES: (CustomerType | "")[] = ["", "retail", "wholesale", "institutional", "hospitality", "agri_dealer"];
const controlClass =
  "h-8 rounded-md border border-border bg-surface px-2.5 text-sm shadow-card outline-none focus-visible:ring-2 focus-visible:ring-ring";

function sortValue(row: CustomerRow, key: SortKey): number | string {
  switch (key) {
    case "revenue":
      return toNumber(row.revenue);
    case "outstanding":
      return toNumber(row.outstanding);
    case "overdue":
      return toNumber(row.overdue);
    case "days_to_pay":
      return row.average_days_to_pay ?? -1;
    case "name":
      return row.name.toLowerCase();
  }
}

export function CustomerTable({ rows }: { rows: CustomerRow[] }) {
  const [query, setQuery] = useState("");
  const [type, setType] = useState<CustomerType | "">("");
  const [sort, setSort] = useState<SortKey>("revenue");

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return rows
      .filter((r) => (!type || r.customer_type === type) && (!q || `${r.name} ${r.code} ${r.city}`.toLowerCase().includes(q)))
      .sort((a, b) => {
        const av = sortValue(a, sort);
        const bv = sortValue(b, sort);
        if (sort === "name") return String(av).localeCompare(String(bv));
        return Number(bv) - Number(av);
      });
  }, [rows, query, type, sort]);

  return (
    <div>
      <div className="flex flex-wrap items-center gap-2 px-5 pt-3">
        <label className="relative">
          <span className="sr-only">Search customers</span>
          <Search className="pointer-events-none absolute top-2 left-2.5 size-4 text-subtle-foreground" aria-hidden="true" />
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Name, code or town" className={`${controlClass} w-56 pl-8`} />
        </label>
        <select aria-label="Customer type" className={controlClass} value={type} onChange={(e) => setType(e.target.value as CustomerType | "")}>
          {TYPES.map((t) => (
            <option key={t} value={t}>
              {t ? titleCase(t) : "All types"}
            </option>
          ))}
        </select>
        <select aria-label="Sort by" className={controlClass} value={sort} onChange={(e) => setSort(e.target.value as SortKey)}>
          {SORTS.map(([key, label]) => (
            <option key={key} value={key}>
              Sort: {label}
            </option>
          ))}
        </select>
        <span className="text-xs text-muted-foreground">{formatInteger(visible.length)} customers</span>
      </div>
      <div className="mt-3">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Customer</TableHead>
              <TableHead className="text-right">Revenue</TableHead>
              <TableHead className="text-right">Change</TableHead>
              <TableHead className="text-right">Orders</TableHead>
              <TableHead className="text-right">Outstanding</TableHead>
              <TableHead className="text-right">Overdue</TableHead>
              <TableHead className="text-right">Credit used</TableHead>
              <TableHead className="text-right">Days to pay</TableHead>
              <TableHead>Last order</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {visible.map((c) => {
              const overLimit = (c.credit_used_pct ?? 0) > 100;
              return (
                <TableRow key={c.customer_id} className="hover:bg-muted/40">
                  <TableCell className="max-w-64">
                    <Link href={`/customers/${c.customer_id}`} className="block truncate font-medium hover:underline">
                      {c.name}
                    </Link>
                    <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                      {c.code} · {titleCase(c.customer_type)} · {c.city}
                      {c.imported ? <Badge tone="info">Imported</Badge> : null}
                    </p>
                  </TableCell>
                  <TableCell className="tabular text-right font-medium">{formatCompactCurrency(c.revenue)}</TableCell>
                  <TableCell className="text-right">
                    <ChangeIndicator change={c.change_pct} sentiment={sentimentFor(c.change_pct, true)} />
                  </TableCell>
                  <TableCell className="tabular text-right text-muted-foreground">{formatInteger(c.orders)}</TableCell>
                  <TableCell className="tabular text-right">{formatCompactCurrency(c.outstanding)}</TableCell>
                  <TableCell className={`tabular text-right ${toNumber(c.overdue) > 0 ? "font-medium text-negative" : "text-muted-foreground"}`}>
                    {toNumber(c.overdue) > 0 ? formatCompactCurrency(c.overdue) : "—"}
                  </TableCell>
                  <TableCell className="text-right">
                    {overLimit ? (
                      <Badge tone="critical">Over limit · {formatPercent(c.credit_used_pct)}</Badge>
                    ) : (
                      <span className="tabular text-muted-foreground">{formatPercent(c.credit_used_pct)}</span>
                    )}
                  </TableCell>
                  <TableCell className="tabular text-right">{c.average_days_to_pay ?? "—"}</TableCell>
                  <TableCell className="tabular text-muted-foreground">{c.last_order_date ? formatDateNumeric(c.last_order_date) : "—"}</TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
