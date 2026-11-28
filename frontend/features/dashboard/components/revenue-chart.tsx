"use client";

import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  CHART_COLORS,
  ChartTooltipFrame,
  ChartTooltipRow,
  SeriesKey,
  hoveredDatum,
  type ChartTooltipProps,
} from "@/components/charts/chart-tooltip";
import { formatAxisCurrency, formatCurrency, formatInteger, formatPercent } from "@/lib/format";

export type RevenueDatum = {
  label: string;
  range: string;
  partialDays: number | null;
  previousRange: string;
  revenue: number;
  previous: number;
  orders: number;
  previousOrders: number;
};

function RevenueTooltip(props: ChartTooltipProps) {
  const datum = hoveredDatum<RevenueDatum>(props);
  if (!datum) return null;
  const change = datum.previous ? ((datum.revenue - datum.previous) / Math.abs(datum.previous)) * 100 : null;
  return (
    <ChartTooltipFrame
      title={
        <>
          {datum.range}
          {datum.partialDays !== null ? (
            <span className="ml-1.5 font-normal text-subtle-foreground">partial · {datum.partialDays} days</span>
          ) : null}
        </>
      }
    >
      <ChartTooltipRow swatch={<SeriesKey color={CHART_COLORS.primary} />} label="Revenue" value={formatCurrency(datum.revenue)} />
      <ChartTooltipRow
        swatch={<SeriesKey color={CHART_COLORS.comparison} />}
        label={`Previous (${datum.previousRange})`}
        value={formatCurrency(datum.previous)}
        muted
      />
      <ChartTooltipRow label="Change" value={formatPercent(change, { signed: true })} />
      <ChartTooltipRow label="Orders" value={`${formatInteger(datum.orders)} (prev. ${formatInteger(datum.previousOrders)})`} />
    </ChartTooltipFrame>
  );
}

export function RevenueChart({ data }: { data: RevenueDatum[] }) {
  return (
    <div className="h-80 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={CHART_COLORS.grid} />
          <XAxis
            dataKey="label"
            tickLine={false}
            axisLine={{ stroke: CHART_COLORS.grid }}
            minTickGap={24}
            tickMargin={8}
            interval="preserveStartEnd"
          />
          <YAxis
            tickFormatter={formatAxisCurrency}
            tickLine={false}
            axisLine={false}
            width={52}
            tickMargin={4}
          />
          <Tooltip
            content={(props) => <RevenueTooltip active={props.active} payload={props.payload} />}
            cursor={{ stroke: CHART_COLORS.cursor, strokeWidth: 1 }}
            isAnimationActive={false}
          />
          <Line
            type="monotone"
            dataKey="previous"
            name="Previous period"
            stroke={CHART_COLORS.comparison}
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4, stroke: CHART_COLORS.surface, strokeWidth: 2 }}
            isAnimationActive={false}
          />
          <Area
            type="monotone"
            dataKey="revenue"
            name="This period"
            stroke={CHART_COLORS.primary}
            strokeWidth={2}
            fill={CHART_COLORS.primary}
            fillOpacity={0.1}
            dot={false}
            activeDot={{ r: 4, stroke: CHART_COLORS.surface, strokeWidth: 2 }}
            isAnimationActive={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

