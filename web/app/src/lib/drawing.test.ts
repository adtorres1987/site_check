import type { Feature, FeatureCollection, Polygon } from "geojson";
import { describe, expect, it } from "vitest";

import { DRAW_STYLES, drawnPolygon, placedVertexCount, siteFromPolygon } from "@/lib/drawing";

const TRIANGLE: Polygon = {
  type: "Polygon",
  coordinates: [
    [
      [-117.2, 34.2],
      [-117.1, 34.2],
      [-117.1, 34.3],
      [-117.2, 34.2],
    ],
  ],
};

function feature(geometry: Feature["geometry"]): Feature {
  return { type: "Feature", properties: {}, geometry };
}

/** What Draw returns while drawing: the placed vertices, the one under the cursor and the closing one. */
function inProgress(placed: [number, number][]): FeatureCollection {
  const cursor: [number, number] = [-117.15, 34.25];
  const ring = placed.length === 0 ? [cursor] : [...placed, cursor, placed[0]];
  return { type: "FeatureCollection", features: [feature({ type: "Polygon", coordinates: [ring] })] };
}

describe("placedVertexCount", () => {
  it("leaves out the vertex under the cursor and the closing one", () => {
    expect(
      placedVertexCount(
        inProgress([
          [-117.2, 34.2],
          [-117.1, 34.2],
          [-117.1, 34.3],
        ]),
      ),
    ).toBe(3);
  });

  it("is zero before the first click and with nothing drawn", () => {
    expect(placedVertexCount(inProgress([]))).toBe(0);
    expect(placedVertexCount({ type: "FeatureCollection", features: [] })).toBe(0);
  });
});

describe("drawnPolygon", () => {
  it("takes the polygon Draw created", () => {
    expect(drawnPolygon([feature(TRIANGLE)])).toEqual(TRIANGLE);
  });

  it("is null when there is no polygon", () => {
    expect(drawnPolygon([])).toBeNull();
    expect(drawnPolygon([feature({ type: "Point", coordinates: [-117.2, 34.2] })])).toBeNull();
  });
});

describe("DRAW_STYLES", () => {
  it("shows the polygon, the line while it has two vertices, and the vertices", () => {
    const types = DRAW_STYLES.map((style) => style.type);

    expect(types).toEqual(["fill", "line", "circle"]);
    expect(new Set(DRAW_STYLES.map((style) => style.id)).size).toBe(DRAW_STYLES.length);
  });
});

describe("siteFromPolygon", () => {
  it("sends the drawn polygon as GeoJSON and previews it", () => {
    const site = siteFromPolygon(TRIANGLE);

    expect(JSON.parse(site.body)).toEqual(TRIANGLE);
    expect(site.preview).toBe(TRIANGLE);
  });
});
