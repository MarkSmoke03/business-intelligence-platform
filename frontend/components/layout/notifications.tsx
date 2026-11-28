import { Bell, CircleAlert, Info, TriangleAlert } from "lucide-react";
import Link from "next/link";

import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Alert, AlertsResponse } from "@/types/api";

const SEVERITY = {
  critical: { icon: CircleAlert, className: "text-status-critical", label: "Critical" },
  warning: { icon: TriangleAlert, className: "text-status-serious", label: "Warning" },
  info: { icon: Info, className: "text-accent", label: "Info" },
} satisfies Record<Alert["severity"], { icon: typeof Info; className: string; label: string }>;

/**
 * Alerts are computed by the API from current data (stock, receivables, deliveries,
 * purchase orders). There is no separate notification store yet.
 */
export function Notifications({ alerts }: { alerts: AlertsResponse | null }) {
  const items = alerts?.alerts ?? [];
  const urgent = items.filter((a) => a.severity !== "info").length;

  return (
    <Popover>
      <PopoverTrigger
        className="relative flex size-9 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
        aria-label={urgent ? `Alerts (${urgent} need attention)` : "Alerts"}
      >
        <Bell className="size-[18px]" />
        {urgent > 0 ? (
          <span className="absolute top-1 right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-status-critical px-1 text-[10px] font-semibold text-white ring-2 ring-surface">
            {urgent}
          </span>
        ) : null}
      </PopoverTrigger>
      <PopoverContent className="w-[22rem] p-0">
        <div className="flex items-baseline justify-between border-b border-border px-4 py-3">
          <p className="text-sm font-semibold">Alerts</p>
          {alerts ? <p className="text-xs text-muted-foreground">As of {formatDate(alerts.as_of)}</p> : null}
        </div>
        {alerts === null ? (
          <p className="px-4 py-6 text-sm text-muted-foreground">Alerts could not be loaded.</p>
        ) : items.length === 0 ? (
          <p className="px-4 py-6 text-sm text-muted-foreground">Nothing needs attention right now.</p>
        ) : (
          <ul className="max-h-96 divide-y divide-border overflow-y-auto">
            {items.map((alert) => {
              const severity = SEVERITY[alert.severity];
              const Icon = severity.icon;
              return (
                <li key={alert.key}>
                  <Link href={alert.href} className="flex gap-3 px-4 py-3 hover:bg-muted/60">
                    <Icon className={cn("mt-0.5 size-4 shrink-0", severity.className)} aria-label={severity.label} />
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-foreground">{alert.title}</p>
                      <p className="mt-0.5 text-xs text-muted-foreground">{alert.message}</p>
                    </div>
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
        <p className="border-t border-border px-4 py-2.5 text-[11px] text-subtle-foreground">
          Generated from current business data.
        </p>
      </PopoverContent>
    </Popover>
  );
}
