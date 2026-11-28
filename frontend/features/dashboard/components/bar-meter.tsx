/** A thin horizontal bar sized relative to the largest value in its set (single hue). */
export function BarMeter({ value, max, label }: { value: number; max: number; label: string }) {
  const pct = max > 0 ? Math.max((value / max) * 100, value > 0 ? 1.5 : 0) : 0;
  return (
    <div className="h-2.5 w-full" role="img" aria-label={label}>
      <div className="h-full rounded-r-[4px] bg-chart-1" style={{ width: `${pct}%` }} />
    </div>
  );
}
