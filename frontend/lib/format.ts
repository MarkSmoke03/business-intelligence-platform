/**
 * Display formatting. Amounts are ZMW, shown with the Kwacha symbol "K".
 * These functions format for humans only — never feed their output back into calculations.
 */

import type { Money } from "@/types/api";

export function toNumber(value: Money | number | null | undefined): number {
  if (value === null || value === undefined) return 0;
  return typeof value === "number" ? value : Number.parseFloat(value);
}

const fullCurrency = new Intl.NumberFormat("en-ZM", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
const wholeCurrency = new Intl.NumberFormat("en-ZM", { maximumFractionDigits: 0 });
const integer = new Intl.NumberFormat("en-ZM", { maximumFractionDigits: 0 });

/** K 1,234,567.89 */
export function formatCurrency(value: Money | number, options: { decimals?: boolean } = {}): string {
  const amount = toNumber(value);
  const sign = amount < 0 ? "−" : "";
  const formatter = options.decimals === false ? wholeCurrency : fullCurrency;
  return `${sign}K ${formatter.format(Math.abs(amount))}`;
}

/** K 950 · K 12.5k · K 1.25M */
export function formatCompactCurrency(value: Money | number): string {
  const amount = toNumber(value);
  const sign = amount < 0 ? "−" : "";
  const abs = Math.abs(amount);
  let body: string;
  if (abs >= 1_000_000) body = `${(abs / 1_000_000).toFixed(2)}M`;
  else if (abs >= 10_000) body = `${(abs / 1_000).toFixed(0)}k`;
  else if (abs >= 1_000) body = `${(abs / 1_000).toFixed(1)}k`;
  else body = integer.format(abs);
  return `${sign}K ${body}`;
}

/** Axis ticks: 0 · 500 · 10K · 1.5M (one compact style per axis). */
export function formatAxisCurrency(value: number): string {
  const abs = Math.abs(value);
  if (abs >= 1_000_000) return `${+(value / 1_000_000).toFixed(1)}M`;
  if (abs >= 10_000) return `${+(value / 1_000).toFixed(0)}K`;
  return integer.format(value);
}

export function formatInteger(value: number | Money): string {
  return integer.format(toNumber(value));
}

export function formatPercent(value: number | null, options: { signed?: boolean } = {}): string {
  if (value === null || Number.isNaN(value)) return "—";
  const sign = options.signed && value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}${Math.abs(value).toFixed(1)}%`;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function parts(iso: string): [number, number, number] {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return [y ?? 1970, m ?? 1, d ?? 1];
}

/** 27 Nov 2026 — parsed from the ISO date string directly, so no time-zone shifting. */
export function formatDate(iso: string, options: { year?: boolean } = {}): string {
  const [y, m, d] = parts(iso);
  const base = `${d} ${MONTHS[m - 1]}`;
  return options.year === false ? base : `${base} ${y}`;
}

/** 27/11/2026 (the business's DD/MM/YYYY preference). */
export function formatDateNumeric(iso: string): string {
  const [y, m, d] = parts(iso);
  return `${String(d).padStart(2, "0")}/${String(m).padStart(2, "0")}/${y}`;
}

export function formatDateRange(start: string, end: string): string {
  const [sy] = parts(start);
  const [ey] = parts(end);
  if (start === end) return formatDate(start);
  return `${formatDate(start, { year: sy !== ey })} – ${formatDate(end)}`;
}

export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  const time = date.toLocaleTimeString("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Africa/Lusaka",
  });
  const day = date.toLocaleDateString("en-CA", { timeZone: "Africa/Lusaka" });
  return `${formatDate(day)}, ${time}`;
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function titleCase(value: string): string {
  return value.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}
