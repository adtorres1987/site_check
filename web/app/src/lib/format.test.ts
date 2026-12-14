import { describe, expect, it } from "vitest";

import { formatAcres, formatCities, formatDate, formatPct } from "@/lib/format";

describe("formatPct", () => {
  it("shows two decimals, like the PDF", () => {
    expect(formatPct(50.0014)).toBe("50.00 %");
    expect(formatPct(100)).toBe("100.00 %");
  });
});

describe("formatAcres", () => {
  it("converts square meters to acres", () => {
    expect(formatAcres(160000)).toBe("39.54 ac");
  });
});

describe("formatDate", () => {
  it("keeps the calendar date of the download", () => {
    expect(formatDate("2026-12-03T00:58:50.727171+00:00")).toBe("2026-12-03");
  });
});

describe("formatCities", () => {
  const city = (name: string, pct: number) => ({ name, area_m2: pct, pct });

  it("names one city without a percentage, like the PDF", () => {
    expect(formatCities([city("Fontana", 100)])).toBe("Fontana");
  });

  it("gives the percentage of each city when the site crosses a city limit", () => {
    expect(formatCities([city("Fontana", 80), city("Rialto", 20)])).toBe("Fontana (80.0%), Rialto (20.0%)");
  });

  it("skips slivers under one percent", () => {
    expect(formatCities([city("Fontana", 99.7), city("Rialto", 0.3)])).toBe("Fontana");
    expect(formatCities([city("Rialto", 0.3)])).toBe("");
  });

  it("is empty when the API sends no cities", () => {
    expect(formatCities([])).toBe("");
    expect(formatCities(undefined)).toBe("");
  });
});
