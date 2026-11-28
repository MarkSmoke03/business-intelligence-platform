import { ArrowDownRight, ArrowRight, ArrowUpRight } from "lucide-react";

import { formatPercent } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Sentiment } from "@/types/api";

const SENTIMENT_CLASS: Record<Sentiment, string> = {
  positive: "text-positive",
  negative: "text-negative",
  neutral: "text-muted-foreground",
};

/** Signed % change with an arrow. Colour reflects whether the change is good, not its sign. */
export function ChangeIndicator({
  change,
  sentiment,
  className,
}: {
  change: number | null;
  sentiment: Sentiment;
  className?: string;
}) {
  if (change === null) {
    return <span className={cn("text-xs text-muted-foreground", className)}>No prior data</span>;
  }
  const Icon = Math.abs(change) < 0.5 ? ArrowRight : change > 0 ? ArrowUpRight : ArrowDownRight;
  return (
    <span className={cn("inline-flex items-center gap-0.5 text-xs font-medium", SENTIMENT_CLASS[sentiment], className)}>
      <Icon className="size-3.5" aria-hidden="true" />
      {formatPercent(change, { signed: true })}
    </span>
  );
}

/** Sentiment for a change when higher is good (revenue) or bad (costs). */
export function sentimentFor(change: number | null, higherIsBetter: boolean): Sentiment {
  if (change === null || Math.abs(change) < 0.5) return "neutral";
  return change > 0 === higherIsBetter ? "positive" : "negative";
}
