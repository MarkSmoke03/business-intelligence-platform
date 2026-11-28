import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";
import { ChangeIndicator } from "@/features/dashboard/components/change-indicator";
import { cn } from "@/lib/utils";
import type { Sentiment } from "@/types/api";

type Props = {
  label: string;
  value: ReactNode;
  detail?: ReactNode;
  change?: { pct: number | null; sentiment: Sentiment; against?: string };
  icon?: ReactNode;
  valueClassName?: string;
};

/** A compact metric: label, value, optional change vs previous period and a detail line. */
export function StatTile({ label, value, detail, change, icon, valueClassName }: Props) {
  return (
    <Card className="p-4">
      <p className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
        {icon}
        {label}
      </p>
      <p className={cn("mt-1.5 text-xl font-semibold tracking-tight", valueClassName)}>{value}</p>
      {change ? (
        <p className="mt-1 flex flex-wrap items-center gap-1 text-xs">
          <ChangeIndicator change={change.pct} sentiment={change.sentiment} />
          {change.against ? <span className="text-muted-foreground">{change.against}</span> : null}
        </p>
      ) : null}
      {detail ? <p className="mt-1 text-xs text-muted-foreground">{detail}</p> : null}
    </Card>
  );
}

export function StatGrid({ children }: { children: ReactNode }) {
  return <div className="grid grid-cols-2 gap-4 lg:grid-cols-3 xl:grid-cols-5">{children}</div>;
}
