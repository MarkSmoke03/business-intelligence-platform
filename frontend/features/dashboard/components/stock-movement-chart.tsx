"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import {
  CHART_COLORS,
  ChartTooltipFrame,
  ChartTooltipRow,
  SeriesKey,
  hoveredDatum,
  type ChartTooltipProps,
} from "@/components/charts/chart-tooltip";
import { formatAxisCurrency, formatCurrency } from "@/lib/format";

export type MovementDatum = { label: string; range: string; inbound: number; outbound: number };

function MovementTooltip(props: ChartTooltipProps) {
  const d = hoveredDatum<MovementDatum>(props);
  if (!d) return null;
  return (
    <ChartTooltipFrame title={d.range}>
      <ChartTooltipRow swatch={<SeriesKey color={CHART_COLORS.primary} shape="square" />} label="Received" value={formatCurrency(d.inbound)} />
      <ChartTooltipRow swatch={<SeriesKey color={CHART_COLORS.secondary} shape="square" />} label="Sold (at cost)" value={formatCurrency(d.outbound)} />
      <ChartTooltipRow label="Net change" value={formatCurrency(d.inbound - d.outbound)} />
    </ChartTooltipFrame>
  );
}

export function StockMovementChart({ data }: { data: MovementDatum[] }) {
  return (
    <div className="h-48 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }} barGap={2} barCategoryGap="20%">
          <CartesianGrid vertical={false} stroke={CHART_COLORS.grid} />
          <XAxis dataKey="label" tickLine={false} axisLine={{ stroke: CHART_COLORS.grid }} minTickGap={16} tickMargin={8} />
          <YAxis tickFormatter={formatAxisCurrency} tickLine={false} axisLine={false} width={48} />
          <Tooltip
            content={(p) => <MovementTooltip active={p.active} payload={p.payload} />}
            cursor={{ fill: "var(--muted)" }}
            isAnimationActive={false}
          />
          <Bar dataKey="inbound" name="Received" fill={CHART_COLORS.primary} maxBarSize={16} radius={[4, 4, 0, 0]} isAnimationActive={false} />
          <Bar dataKey="outbound" name="Sold (at cost)" fill={CHART_COLORS.secondary} maxBarSize={16} radius={[4, 4, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
