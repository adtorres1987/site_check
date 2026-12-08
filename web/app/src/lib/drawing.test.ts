import { describe, expect, it } from "vitest";

import { canClose, closePolygon, draftFeatures, type LngLat, siteFromPolygon } from "@/lib/drawing";

const TRIANGLE: LngLat[] = [
  [-117.2, 34.2],
  [-117.1, 34.2],
  [-117.1, 34.3],
];

describe("canClose", () => {
  it("needs at least three vertices", () => {
    expect(canClose(TRIANGLE.slice(0, 2))).toBe(false);
    expect(canClose(TRIANGLE)).toBe(true);
  });
});

describe("closePolygon", () => {
  it("closes the ring by repeating the first vertex", () => {
    const polygon = closePolygon(TRIANGLE);

    expect(polygon.type).toBe("Polygon");
    expect(polygon.coordinates).toEqual([[...TRIANGLE, TRIANGLE[0]]]);
  });

  it("refuses fewer than three vertices", () => {
    expect(() => closePolygon(TRIANGLE.slice(0, 2))).toThrow(/3 vertices/);
  });
});

describe("draftFeatures", () => {
  it("shows the vertices and the line drawn so far", () => {
    const features = draftFeatures(TRIANGLE).features;

    expect(features.filter((f) => f.geometry.type === "Point")).toHaveLength(3);
    const lines = features.filter((f) => f.geometry.type === "LineString");
    expect(lines).toHaveLength(1);
    expect(lines[0].geometry).toEqual({ type: "LineString", coordinates: TRIANGLE });
  });

  it("draws no line for a single vertex", () => {
    const features = draftFeatures(TRIANGLE.slice(0, 1)).features;

    expect(features.map((f) => f.geometry.type)).toEqual(["Point"]);
  });
});

describe("siteFromPolygon", () => {
  it("sends the drawn polygon as GeoJSON and previews it", () => {
    const polygon = closePolygon(TRIANGLE);

    const site = siteFromPolygon(polygon);

    expect(JSON.parse(site.body)).toEqual(polygon);
    expect(site.preview).toBe(polygon);
  });
});
