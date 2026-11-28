"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import {
  CHART_COLORS,
  ChartTooltipFrame,
  ChartTooltipRow,
  hoveredDatum,
  type ChartTooltipProps,
} from "@/components/charts/chart-tooltip";
import { formatInteger } from "@/lib/format";

export type OrdersDatum = { label: string; range: string; orders: number; previousOrders: number };

function OrdersTooltip(props: ChartTooltipProps) {
  const d = hoveredDatum<OrdersDatum>(props);
  if (!d) return null;
  return (
    <ChartTooltipFrame title={d.range}>
      <ChartTooltipRow label="Orders" value={formatInteger(d.orders)} />
      <ChartTooltipRow label="Previous period" value={formatInteger(d.previousOrders)} muted />
    </ChartTooltipFrame>
  );
}

export function OrdersChart({ data }: { data: OrdersDatum[] }) {
  return (
    <div className="h-52 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }} barCategoryGap={2}>
          <CartesianGrid vertical={false} stroke={CHART_COLORS.grid} />
          <XAxis dataKey="label" tickLine={false} axisLine={{ stroke: CHART_COLORS.grid }} minTickGap={20} tickMargin={8} />
          <YAxis tickLine={false} axisLine={false} width={32} allowDecimals={false} />
          <Tooltip
            content={(p) => <OrdersTooltip active={p.active} payload={p.payload} />}
            cursor={{ fill: "var(--muted)" }}
            isAnimationActive={false}
          />
          <Bar dataKey="orders" fill={CHART_COLORS.primary} maxBarSize={24} radius={[4, 4, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
