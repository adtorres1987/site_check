import { describe, expect, it } from "vitest";

import { classColor, classFeatures, NO_DATA_CLASS } from "@/lib/hazardStyle";
import type { LayerResult } from "@/lib/types";

const SQUARE = {
  type: "Polygon" as const,
  coordinates: [
    [
      [0, 0],
      [1, 0],
      [1, 1],
      [0, 0],
    ],
  ],
};

const LAYER: LayerResult = {
  layer_id: "fhsz_sra",
  title: "FHSZ SRA",
  publisher: "CAL FIRE / OSFM",
  status: "adopted",
  notes: "",
  source_url: "",
  info_url: "",
  downloaded_at: "2026-12-03T00:58:50+00:00",
  classes: [
    { hazard_class: "Very High", area_m2: 60, pct: 60, geometry: SQUARE },
    { hazard_class: "Unlisted", area_m2: 30, pct: 30, geometry: SQUARE },
    { hazard_class: NO_DATA_CLASS, area_m2: 10, pct: 10, geometry: null },
  ],
};

describe("classColor", () => {
  it("uses the same color as the PDF for known classes", () => {
    expect(classColor("Very High", 0)).toBe("#b3172b");
    expect(classColor("X", 0)).toBe("#cce6fa");
  });

  it("gives unknown classes a fallback color by position", () => {
    expect(classColor("Unlisted", 0)).not.toBe(classColor("Unlisted", 1));
  });
});

describe("classFeatures", () => {
  it("makes one colored feature per class that has a geometry", () => {
    const features = classFeatures(LAYER).features;

    expect(features).toHaveLength(2);
    expect(features[0].properties).toEqual({ hazard_class: "Very High", color: "#b3172b" });
    expect(features[1].properties?.color).toBe(classColor("Unlisted", 1));
  });
});
