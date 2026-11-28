import { EmptyState, ErrorState } from "@/components/feedback";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { dashboardApi, type DashboardParams } from "@/features/dashboard/api";
import { BarMeter } from "@/features/dashboard/components/bar-meter";
import { ChangeIndicator, sentimentFor } from "@/features/dashboard/components/change-indicator";
import { formatCompactCurrency, formatCurrency, formatPercent, titleCase, toNumber } from "@/lib/format";
import { settle } from "@/lib/settle";

export async function ExpensePanel({ params }: { params: DashboardParams }) {
  const result = await settle(dashboardApi.expenses(params));
  if (!result.ok) {
    return (
      <Card className="h-full">
        <CardHeader title="Expenses by category" />
        <ErrorState message={result.error.message} />
      </Card>
    );
  }
  const { categories, total, previous_total } = result.data;
  const max = Math.max(...categories.map((c) => toNumber(c.amount)));
  const totalChange = toNumber(previous_total)
    ? ((toNumber(total) - toNumber(previous_total)) / toNumber(previous_total)) * 100
    : null;

  return (
    <Card className="h-full">
      <CardHeader title="Expenses by category" description="Operating expenses · change vs previous period" />
      <CardBody>
        {toNumber(total) === 0 ? (
          <EmptyState title="No expenses recorded" description="No operating expenses are dated in this period." />
        ) : (
          <>
            <div className="mb-5">
              <p className="text-2xl font-semibold tracking-tight">{formatCurrency(total, { decimals: false })}</p>
              <div className="mt-1 flex items-center gap-1.5 text-xs">
                <ChangeIndicator change={totalChange} sentiment={sentimentFor(totalChange, false)} />
                <span className="text-muted-foreground">vs {formatCurrency(previous_total, { decimals: false })}</span>
              </div>
            </div>
            <ul className="flex flex-col gap-3.5">
              {categories.map((c) => {
                const amount = toNumber(c.amount);
                const name = titleCase(c.category);
                return (
                  <li key={c.category}>
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <div className="-mx-2 rounded-md px-2 py-1 hover:bg-muted/60" tabIndex={0}>
                          <div className="mb-1.5 flex items-baseline justify-between gap-3 text-xs">
                            <span className="font-medium text-foreground">{name}</span>
                            <span className="flex items-baseline gap-2">
                              <span className="tabular font-medium">{formatCompactCurrency(amount)}</span>
                              <span className="tabular w-10 text-right text-subtle-foreground">
                                {formatPercent(c.share_pct)}
                              </span>
                              <ChangeIndicator
                                change={c.change_pct}
                                sentiment={sentimentFor(c.change_pct, false)}
                                className="w-16 justify-end"
                              />
                            </span>
                          </div>
                          <BarMeter value={amount} max={max} label={`${name}: ${formatCurrency(amount)}`} />
                        </div>
                      </TooltipTrigger>
                      <TooltipContent side="left">
                        <p className="font-medium">{name}</p>
                        <p className="mt-1 text-muted-foreground">
                          This period <span className="tabular text-foreground">{formatCurrency(c.amount)}</span>
                        </p>
                        <p className="text-muted-foreground">
                          Previous <span className="tabular text-foreground">{formatCurrency(c.previous_amount)}</span>
                        </p>
                      </TooltipContent>
                    </Tooltip>
                  </li>
                );
              })}
            </ul>
            <p className="mt-4 text-[11px] text-subtle-foreground">Columns: amount · share of total · change</p>
          </>
        )}
      </CardBody>
    </Card>
  );
}
