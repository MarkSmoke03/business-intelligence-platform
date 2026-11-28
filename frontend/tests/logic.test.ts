import { describe, expect, it } from "vitest";

import { sentimentFor } from "@/features/dashboard/components/change-indicator";
import { precheckFile } from "@/features/imports/api";
import { shiftIsoDate } from "@/lib/dates";
import { parseGranularity, parsePage, parsePeriod } from "@/lib/period";
import { safeNextPath } from "@/lib/redirects";

describe("URL parameters", () => {
  it("falls back to the page's default period", () => {
    expect(parsePeriod("90d")).toBe("90d");
    expect(parsePeriod("bogus")).toBe("30d");
    expect(parsePeriod(undefined, "12m")).toBe("12m");
  });

  it("accepts only known granularities and positive pages", () => {
    expect(parseGranularity("weekly")).toBe("weekly");
    expect(parseGranularity("hourly")).toBeUndefined();
    expect(parsePage("3")).toBe(3);
    expect(parsePage("-2")).toBe(1);
    expect(parsePage("abc")).toBe(1);
  });
});

describe("change sentiment", () => {
  it("depends on whether higher is better", () => {
    expect(sentimentFor(12, true)).toBe("positive");
    expect(sentimentFor(12, false)).toBe("negative");
    expect(sentimentFor(-5, false)).toBe("positive");
    expect(sentimentFor(0.2, true)).toBe("neutral");
    expect(sentimentFor(null, true)).toBe("neutral");
  });
});

describe("dates", () => {
  it("shifts across month and year boundaries", () => {
    expect(shiftIsoDate("2026-03-01", -31)).toBe("2026-01-29");
    expect(shiftIsoDate("2025-12-31", 1)).toBe("2026-01-01");
  });
});

describe("sign-in redirect", () => {
  it("only allows paths on this site", () => {
    expect(safeNextPath("/imports?x=1")).toBe("/imports?x=1");
    expect(safeNextPath("https://evil.example")).toBe("/");
    expect(safeNextPath("//evil.example")).toBe("/");
    expect(safeNextPath("/\\evil.example")).toBe("/");
    expect(safeNextPath("/login")).toBe("/");
    expect(safeNextPath(null)).toBe("/");
  });
});

describe("upload pre-check", () => {
  const file = (name: string, size: number) => new File([new Uint8Array(size)], name);

  it("accepts CSV and Excel within the size limit", () => {
    expect(precheckFile(file("expenses.csv", 100))).toBeNull();
    expect(precheckFile(file("November.XLSX", 100))).toBeNull();
  });

  it("explains what is wrong otherwise", () => {
    expect(precheckFile(file("old.xls", 100))).toMatch(/\.xls/);
    expect(precheckFile(file("notes.pdf", 100))).toMatch(/Only \.csv and \.xlsx/);
    expect(precheckFile(file("empty.csv", 0))).toMatch(/empty/);
    expect(precheckFile(file("huge.csv", 10 * 1024 * 1024 + 1))).toMatch(/10 MB/);
  });
});
