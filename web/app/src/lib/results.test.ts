import { describe, expect, it } from "vitest";

import { fireNoticeLayerId, selectLayer } from "@/lib/results";
import type { LayerResult, SiteCheckResult } from "@/lib/types";

const SQUARE = { type: "Polygon" as const, coordinates: [] };

function layer(layerId: string, hasGeometry: boolean): LayerResult {
  return {
    layer_id: layerId,
    title: layerId,
    publisher: "",
    status: "",
    notes: "",
    source_url: "",
    info_url: "",
    downloaded_at: "",
    classes: [{ hazard_class: "X", area_m2: 1, pct: 100, geometry: hasGeometry ? SQUARE : null }],
  };
}

const RESULT: SiteCheckResult = {
  schema_version: 1,
  region: "",
  site_area_m2: 1,
  site: SQUARE,
  layers: [layer("fhsz_lra", false), layer("fhsz_sra", true), layer("nfhl", true)],
};

describe("selectLayer", () => {
  it("keeps the layer the user chose", () => {
    expect(selectLayer(RESULT, "nfhl")?.layer_id).toBe("nfhl");
  });

  it("starts with the first layer that has zones to draw", () => {
    expect(selectLayer(RESULT, null)?.layer_id).toBe("fhsz_sra");
    expect(selectLayer(RESULT, "gone")?.layer_id).toBe("fhsz_sra");
  });

  it("has nothing to show without a result", () => {
    expect(selectLayer(null, "nfhl")).toBeNull();
  });
});

describe("fireNoticeLayerId", () => {
  it("puts the two-fire-layers notice before the first fire layer", () => {
    expect(fireNoticeLayerId(RESULT)).toBe("fhsz_lra");
  });

  it("skips the notice unless both fire layers are in the result", () => {
    const onlySra = { ...RESULT, layers: [layer("fhsz_sra", true), layer("nfhl", true)] };

    expect(fireNoticeLayerId(onlySra)).toBeNull();
  });
});
