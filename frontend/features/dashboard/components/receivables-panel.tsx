import { CircleAlert, Clock } from "lucide-react";

import { EmptyState, ErrorState } from "@/components/feedback";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { dashboardApi, type DashboardParams } from "@/features/dashboard/api";
import { formatCompactCurrency, formatCurrency, formatDate, formatInteger, formatPercent, toNumber } from "@/lib/format";
import { settle } from "@/lib/settle";
import { cn } from "@/lib/utils";
import type { AgeingBucket } from "@/types/api";

// Ordinal ramp (validated): older debt reads darker. Text inside each block is chosen for contrast.
const BUCKETS: Record<AgeingBucket, { label: string; fill: string; text: string }> = {
  "0-30": { label: "0–30 days", fill: "bg-ordinal-1", text: "text-foreground" },
  "31-60": { label: "31–60 days", fill: "bg-ordinal-2", text: "text-white" },
  "61-90": { label: "61–90 days", fill: "bg-ordinal-3", text: "text-white" },
  "90+": { label: "90+ days", fill: "bg-ordinal-4", text: "text-white" },
};
const MIN_SHARE_FOR_LABEL = 12;

export async function ReceivablesPanel({ params }: { params: DashboardParams }) {
  const result = await settle(dashboardApi.receivables(params));
  if (!result.ok) {
    return (
      <Card className="h-full">
        <CardHeader title="Receivables" />
        <ErrorState message={result.error.message} />
      </Card>
    );
  }
  const r = result.data;
  const total = toNumber(r.total_outstanding);

  return (
    <Card className="h-full">
      <CardHeader title="Receivables" description={`Unpaid customer invoices as of ${formatDate(r.as_of)}`} />
      <CardBody>
        {total === 0 ? (
          <EmptyState title="No outstanding invoices" description="Every issued invoice has been paid." />
        ) : (
          <>
            <dl className="grid grid-cols-3 gap-4">
              <div>
                <dt className="text-xs text-muted-foreground">Total outstanding</dt>
                <dd className="mt-1 text-xl font-semibold tracking-tight">{formatCompactCurrency(total)}</dd>
              </div>
              <div>
                <dt className="flex items-center gap-1 text-xs text-muted-foreground">
                  <Clock className="size-3.5" aria-hidden="true" /> Current
                </dt>
                <dd className="mt-1 text-xl font-semibold tracking-tight">{formatCompactCurrency(r.current_amount)}</dd>
                <dd className="text-xs text-muted-foreground">{formatInteger(r.current_count)} invoices not yet due</dd>
              </div>
              <div>
                <dt className="flex items-center gap-1 text-xs text-muted-foreground">
                  <CircleAlert className="size-3.5 text-status-critical" aria-hidden="true" /> Overdue
                </dt>
                <dd className="mt-1 text-xl font-semibold tracking-tight text-negative">
                  {formatCompactCurrency(r.overdue_amount)}
                </dd>
                <dd className="text-xs text-muted-foreground">{formatInteger(r.overdue_count)} invoices past due</dd>
              </div>
            </dl>

            <h3 className="mt-6 mb-2 text-xs font-medium text-muted-foreground">Ageing by invoice date</h3>
            <div className="flex h-7 w-full gap-0.5" role="img" aria-label="Receivables by age">
              {r.ageing.map((b) => {
                const amount = toNumber(b.amount);
                if (amount <= 0) return null;
                const share = (amount / total) * 100;
                const style = BUCKETS[b.bucket];
                return (
                  <Tooltip key={b.bucket}>
                    <TooltipTrigger asChild>
                      <div
                        tabIndex={0}
                        className={cn("flex min-w-1 items-center rounded-[4px] px-2 text-[11px] font-medium", style.fill, style.text)}
                        style={{ width: `${share}%` }}
                        aria-label={`${style.label}: ${formatCurrency(amount)} (${formatPercent(share)})`}
                      >
                        {share >= MIN_SHARE_FOR_LABEL ? `${Math.round(share)}%` : null}
                      </div>
                    </TooltipTrigger>
                    <TooltipContent>
                      <p className="font-medium">{style.label}</p>
                      <p className="tabular mt-0.5 text-muted-foreground">
                        {formatCurrency(amount)} · {formatInteger(b.invoice_count)} invoices · {formatPercent(share)}
                      </p>
                    </TooltipContent>
                  </Tooltip>
                );
              })}
            </div>
            <ul className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs sm:grid-cols-4">
              {r.ageing.map((b) => (
                <li key={b.bucket}>
                  <span className="flex items-center gap-1.5 text-muted-foreground">
                    <span className={cn("size-2.5 rounded-[3px]", BUCKETS[b.bucket].fill)} aria-hidden="true" />
                    {BUCKETS[b.bucket].label}
                  </span>
                  <span className="tabular mt-0.5 block pl-4 font-medium">{formatCompactCurrency(b.amount)}</span>
                </li>
              ))}
            </ul>

            <h3 className="mt-6 mb-1 text-xs font-medium text-muted-foreground">Largest overdue balances</h3>
            {r.top_overdue_customers.length === 0 ? (
              <p className="text-xs text-muted-foreground">No customer is overdue.</p>
            ) : (
              <ul className="divide-y divide-border">
                {r.top_overdue_customers.map((c) => (
                  <li key={c.customer_id} className="flex items-center justify-between gap-3 py-2 text-sm">
                    <div className="min-w-0">
                      <p className="truncate font-medium">{c.customer_name}</p>
                      <p className="text-xs text-muted-foreground">
                        {formatInteger(c.open_invoice_count)} open invoices · oldest {formatInteger(c.oldest_invoice_age_days)} days
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="tabular font-medium text-negative">{formatCompactCurrency(c.overdue)}</p>
                      <p className="tabular text-xs text-muted-foreground">of {formatCompactCurrency(c.outstanding)}</p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </CardBody>
    </Card>
  );
}

