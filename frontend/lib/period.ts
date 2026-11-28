import type { Granularity, PeriodPreset } from "@/types/api";

export const PERIOD_PRESETS: { value: PeriodPreset; label: string; comparison: string }[] = [
  { value: "7d", label: "Last 7 days", comparison: "previous 7 days" },
  { value: "30d", label: "Last 30 days", comparison: "previous 30 days" },
  { value: "90d", label: "Last 90 days", comparison: "previous 90 days" },
  { value: "12m", label: "Last 12 months", comparison: "previous 12 months" },
  { value: "ytd", label: "Year to date", comparison: "previous period" },
];

export const DEFAULT_PERIOD: PeriodPreset = "30d";

export function parsePeriod(value: string | string[] | undefined, fallback: PeriodPreset = DEFAULT_PERIOD): PeriodPreset {
  const match = PERIOD_PRESETS.find((p) => p.value === value);
  return match?.value ?? fallback;
}

export function parseGranularity(value: string | string[] | undefined): Granularity | undefined {
  return value === "daily" || value === "weekly" || value === "monthly" ? value : undefined;
}

export function parsePage(value: string | string[] | undefined): number {
  const page = Number.parseInt(typeof value === "string" ? value : "1", 10);
  return Number.isFinite(page) && page > 0 ? page : 1;
}

export function comparisonLabel(preset: PeriodPreset | null): string {
  return PERIOD_PRESETS.find((p) => p.value === preset)?.comparison ?? "previous period";
}
