"use client";

import { Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import {
  CHART_COLORS,
  ChartTooltipFrame,
  ChartTooltipRow,
  SeriesKey,
  hoveredDatum,
  type ChartTooltipProps,
} from "@/components/charts/chart-tooltip";
import { formatAxisCurrency, formatCurrency, formatInteger } from "@/lib/format";

export type ColumnSeries = { key: string; label: string; color: string };
export type ColumnDatum = { label: string; title: string } & Record<string, number | string>;

type Props = {
  data: ColumnDatum[];
  series: ColumnSeries[];
  format?: "currency" | "count";
  height?: string;
};

/**
 * Columns for one or two series on a single axis (never a dual axis). Negative values hang
 * below a zero line. Series identity is shown by the caller's legend; values via tooltip and
 * the caller's data-table view.
 */
export function ColumnChart({ data, series, format = "currency", height = "h-60" }: Props) {
  const fmt = (v: number) => (format === "currency" ? formatCurrency(v) : formatInteger(v));
  const hasNegative = data.some((d) => series.some((s) => Number(d[s.key]) < 0));

  function TooltipContent(props: ChartTooltipProps) {
    const d = hoveredDatum<ColumnDatum>(props);
    if (!d) return null;
    return (
      <ChartTooltipFrame title={d.title}>
        {series.map((s) => (
          <ChartTooltipRow
            key={s.key}
            swatch={series.length > 1 ? <SeriesKey color={s.color} shape="square" /> : undefined}
            label={s.label}
            value={fmt(Number(d[s.key]))}
          />
        ))}
      </ChartTooltipFrame>
    );
  }

  return (
    <div className={`${height} w-full`}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }} barGap={2} barCategoryGap="20%">
          <CartesianGrid vertical={false} stroke={CHART_COLORS.grid} />
          <XAxis dataKey="label" tickLine={false} axisLine={{ stroke: CHART_COLORS.grid }} minTickGap={12} tickMargin={8} />
          <YAxis
            tickFormatter={format === "currency" ? formatAxisCurrency : (v: number) => formatInteger(v)}
            tickLine={false}
            axisLine={false}
            width={format === "currency" ? 52 : 36}
            allowDecimals={false}
          />
          {hasNegative ? <ReferenceLine y={0} stroke={CHART_COLORS.axis} /> : null}
          <Tooltip
            content={(p) => <TooltipContent active={p.active} payload={p.payload} />}
            cursor={{ fill: "var(--muted)" }}
            isAnimationActive={false}
          />
          {series.map((s) => (
            <Bar
              key={s.key}
              dataKey={s.key}
              name={s.label}
              fill={s.color}
              maxBarSize={series.length > 1 ? 16 : 24}
              radius={[4, 4, 0, 0]}
              isAnimationActive={false}
            />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
