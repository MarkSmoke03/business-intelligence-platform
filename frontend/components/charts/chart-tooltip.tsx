import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** Shared tooltip chrome for charts: title line + rows of key / value. */
export function ChartTooltipFrame({ title, children }: { title: ReactNode; children: ReactNode }) {
  return (
    <div className="min-w-48 rounded-md border border-border bg-surface px-3 py-2.5 text-xs shadow-popover">
      <p className="mb-1.5 font-medium text-foreground">{title}</p>
      <div className="flex flex-col gap-1">{children}</div>
    </div>
  );
}

export function ChartTooltipRow({
  swatch,
  label,
  value,
  muted,
}: {
  swatch?: ReactNode;
  label: ReactNode;
  value: ReactNode;
  muted?: boolean;
}) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span className={cn("flex items-center gap-1.5", muted ? "text-subtle-foreground" : "text-muted-foreground")}>
        {swatch}
        {label}
      </span>
      <span className={cn("tabular font-medium", muted ? "text-muted-foreground" : "text-foreground")}>{value}</span>
    </div>
  );
}

/** A short line key (for line series) or a square (for bars). Colour = identity; text stays neutral. */
export function SeriesKey({ color, shape = "line" }: { color: string; shape?: "line" | "square" }) {
  return shape === "line" ? (
    <span className="inline-block h-0.5 w-3 rounded-full" style={{ background: color }} aria-hidden="true" />
  ) : (
    <span className="inline-block size-2.5 rounded-[3px]" style={{ background: color }} aria-hidden="true" />
  );
}

export function ChartLegend({ items }: { items: { key: string; color: string; label: string; value?: string; shape?: "line" | "square" }[] }) {
  return (
    <ul className="flex flex-wrap items-center gap-x-5 gap-y-1 text-xs">
      {items.map((item) => (
        <li key={item.key} className="flex items-center gap-1.5 text-muted-foreground">
          <SeriesKey color={item.color} shape={item.shape} />
          <span>{item.label}</span>
          {item.value ? <span className="tabular font-medium text-foreground">{item.value}</span> : null}
        </li>
      ))}
    </ul>
  );
}

export const CHART_COLORS = {
  primary: "var(--chart-1)",
  secondary: "var(--chart-2)",
  comparison: "var(--chart-comparison)",
  grid: "var(--chart-grid)",
  axis: "var(--chart-axis)",
  surface: "var(--surface)",
  cursor: "var(--border-strong)",
} as const;

/** The subset of Recharts' tooltip props our custom tooltips use. */
export type ChartTooltipProps = { active?: boolean; payload?: ReadonlyArray<{ payload?: unknown }> };

/** The data row under the cursor, typed by the caller. */
export function hoveredDatum<T>(props: ChartTooltipProps): T | undefined {
  return props.active ? (props.payload?.[0]?.payload as T | undefined) : undefined;
}
