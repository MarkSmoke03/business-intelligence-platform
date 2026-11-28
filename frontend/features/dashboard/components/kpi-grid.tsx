
import { ErrorState } from "@/components/feedback";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { dashboardApi, type DashboardParams } from "@/features/dashboard/api";
import { ChangeIndicator } from "@/features/dashboard/components/change-indicator";
import { InfoTip } from "@/features/dashboard/components/info-tip";
import { formatCurrency, formatDateRange, formatInteger } from "@/lib/format";
import { comparisonLabel } from "@/lib/period";
import { settle } from "@/lib/settle";
import type { Kpi, PeriodPreset } from "@/types/api";

function formatValue(kpi: Kpi, value: string): string {
  return kpi.format === "count" ? formatInteger(value) : formatCurrency(value, { decimals: false });
}

function KpiCard({ kpi, preset }: { kpi: Kpi; preset: PeriodPreset | null }) {
  const isLoss = kpi.format === "currency" && Number.parseFloat(kpi.value) < 0;
  return (
    <Card className="flex flex-col p-5">
      <div className="flex items-center gap-1.5">
        <h3 className="text-[13px] font-medium text-muted-foreground">{kpi.label}</h3>
        <InfoTip label={`How ${kpi.label} is calculated`}>{kpi.definition}</InfoTip>
      </div>
      <p className={`mt-2 text-[26px] leading-8 font-semibold tracking-tight ${isLoss ? "text-negative" : "text-foreground"}`}>
        {formatValue(kpi, kpi.value)}
      </p>
      <div className="mt-1.5 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-xs">
        <ChangeIndicator change={kpi.change_pct} sentiment={kpi.sentiment} />
        <span className="text-muted-foreground">
          vs {comparisonLabel(preset)} ({formatValue(kpi, kpi.previous_value)})
        </span>
      </div>
      <p className="mt-4 border-t border-border pt-3 text-xs leading-relaxed text-muted-foreground">{kpi.context}</p>
    </Card>
  );
}

export async function KpiGrid({ params }: { params: DashboardParams }) {
  const result = await settle(dashboardApi.kpis(params));
  if (!result.ok) {
    return (
      <Card>
        <ErrorState title="Key metrics could not be loaded" message={result.error.message} />
      </Card>
    );
  }
  const { kpis, period } = result.data;
  return (
    <section aria-labelledby="kpi-heading">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="kpi-heading" className="text-sm font-semibold">
          Key metrics
        </h2>
        <p className="text-xs text-muted-foreground">
          {formatDateRange(period.current.start, period.current.end)}
          <span className="text-subtle-foreground"> · compared with </span>
          {formatDateRange(period.previous.start, period.previous.end)}
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {kpis.map((kpi) => (
          <KpiCard key={kpi.key} kpi={kpi} preset={period.preset} />
        ))}
      </div>
    </section>
  );
}

export function KpiGridSkeleton() {
  return (
    <section>
      <Skeleton className="mb-3 h-5 w-40" />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 6 }, (_, i) => (
          <Card key={i} className="p-5">
            <Skeleton className="h-4 w-28" />
            <Skeleton className="mt-3 h-7 w-40" />
            <Skeleton className="mt-2 h-4 w-52" />
            <Skeleton className="mt-5 h-4 w-full" />
          </Card>
        ))}
      </div>
    </section>
  );
}

