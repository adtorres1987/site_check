import { describe, expect, it } from "vitest";

import { formatAcres, formatDate, formatPct } from "@/lib/format";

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
