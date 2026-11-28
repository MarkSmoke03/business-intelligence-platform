"use client";

import { SegmentedControl } from "@/components/ui/segmented-control";
import { useSearchParamUpdater } from "@/hooks/use-search-param-updater";
import type { Granularity } from "@/types/api";

const LABELS: Record<Granularity, string> = { daily: "Daily", weekly: "Weekly", monthly: "Monthly" };

export function GranularityToggle({ value, available }: { value: Granularity; available: Granularity[] }) {
  const { update, pending } = useSearchParamUpdater();
  return (
    <SegmentedControl
      ariaLabel="Chart granularity"
      value={value}
      className={pending ? "opacity-70" : undefined}
      onChange={(next) => update({ granularity: next })}
      options={(Object.keys(LABELS) as Granularity[]).map((g) => ({
        value: g,
        label: LABELS[g],
        disabled: !available.includes(g),
      }))}
    />
  );
}
