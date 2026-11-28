import { describe, expect, it } from "vitest";

import {
  formatAxisCurrency,
  formatCompactCurrency,
  formatCurrency,
  formatDate,
  formatDateNumeric,
  formatDateRange,
  formatFileSize,
  formatPercent,
  toNumber,
} from "@/lib/format";

const NBSP = " ";

describe("money", () => {
  it("parses API decimal strings", () => {
    expect(toNumber("1234.56")).toBe(1234.56);
    expect(toNumber(null)).toBe(0);
  });

  it("formats Kwacha with separators and sign", () => {
    expect(formatCurrency("1234567.8")).toBe(`K${NBSP}1,234,567.80`);
    expect(formatCurrency(-220, { decimals: false })).toBe(`−K${NBSP}220`);
  });

  it("compacts large amounts", () => {
    expect(formatCompactCurrency(950)).toBe(`K${NBSP}950`);
    expect(formatCompactCurrency(1500)).toBe(`K${NBSP}1.5k`);
    expect(formatCompactCurrency(54_300)).toBe(`K${NBSP}54k`);
    expect(formatCompactCurrency("2194315.64")).toBe(`K${NBSP}2.19M`);
    expect(formatCompactCurrency(-723_567)).toBe(`−K${NBSP}724k`);
  });

  it("uses one compact style per axis", () => {
    expect(formatAxisCurrency(0)).toBe("0");
    expect(formatAxisCurrency(9000)).toBe("9,000");
    expect(formatAxisCurrency(270_000)).toBe("270K");
    expect(formatAxisCurrency(4_500_000)).toBe("4.5M");
  });
});

describe("percentages", () => {
  it("signs only when asked and shows a dash for undefined change", () => {
    expect(formatPercent(12.04, { signed: true })).toBe("+12.0%");
    expect(formatPercent(-3.3)).toBe("−3.3%");
    expect(formatPercent(null)).toBe("—");
  });
});

describe("dates", () => {
  it("formats ISO dates without time-zone shifts", () => {
    expect(formatDate("2026-11-27")).toBe("27 Nov 2026");
    expect(formatDate("2026-01-01", { year: false })).toBe("1 Jan");
    expect(formatDateNumeric("2026-03-05")).toBe("05/03/2026");
  });

  it("shortens ranges within one year", () => {
    expect(formatDateRange("2026-10-29", "2026-11-27")).toBe("29 Oct – 27 Nov 2026");
    expect(formatDateRange("2025-11-28", "2026-11-27")).toBe("28 Nov 2025 – 27 Nov 2026");
    expect(formatDateRange("2026-03-01", "2026-03-01")).toBe("1 Mar 2026");
  });
});

it("formats file sizes", () => {
  expect(formatFileSize(636)).toBe("636 B");
  expect(formatFileSize(5_632)).toBe("5.5 KB");
  expect(formatFileSize(10 * 1024 * 1024)).toBe("10.0 MB");
});
