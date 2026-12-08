import { describe, expect, it } from "vitest";

import { boundsOf, outlineOf } from "@/lib/geometry";

describe("boundsOf", () => {
  it("covers every ring of a multipolygon", () => {
    const bounds = boundsOf({
      type: "MultiPolygon",
      coordinates: [
        [
          [
            [-117.2, 34.2],
            [-117.1, 34.25],
            [-117.2, 34.2],
          ],
        ],
        [
          [
            [-116.9, 34.4],
            [-116.95, 34.1],
            [-116.9, 34.4],
          ],
        ],
      ],
    });

    expect(bounds).toEqual([
      [-117.2, 34.1],
      [-116.9, 34.4],
    ]);
  });
});

describe("outlineOf", () => {
  it("turns every ring into a line, so even a bowtie (zero area) is drawn", () => {
    const ring = [
      [0, 0],
      [1, 1],
      [1, 0],
      [0, 1],
      [0, 0],
    ];

    expect(outlineOf({ type: "Polygon", coordinates: [ring] })).toEqual({
      type: "MultiLineString",
      coordinates: [ring],
    });
    expect(outlineOf({ type: "MultiPolygon", coordinates: [[ring], [ring, ring]] }).coordinates).toHaveLength(3);
  });
});
