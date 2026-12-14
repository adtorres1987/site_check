/** Minimal geometry helpers for framing the map. */
import type { MultiLineString, Position } from "geojson";

import type { SiteGeometry } from "@/lib/types";

export type Bounds = [[number, number], [number, number]];

/** Rectangle [[west, south], [east, north]] that contains the geometry. */
export function boundsOf(geometry: SiteGeometry): Bounds {
  const positions = allPositions(geometry);
  const lons = positions.map((position) => position[0]);
  const lats = positions.map((position) => position[1]);
  return [
    [Math.min(...lons), Math.min(...lats)],
    [Math.max(...lons), Math.max(...lats)],
  ];
}

/**
 * The rings of the geometry as lines. MapLibre drops zero-area rings
 * (a "bowtie" that crosses itself), so the outline is drawn
 * with lines and the user always sees what they uploaded.
 */
export function outlineOf(geometry: SiteGeometry): MultiLineString {
  return { type: "MultiLineString", coordinates: polygonsOf(geometry).flat(1) };
}

function allPositions(geometry: SiteGeometry): Position[] {
  return polygonsOf(geometry).flat(2);
}

function polygonsOf(geometry: SiteGeometry): Position[][][] {
  return geometry.type === "Polygon" ? [geometry.coordinates] : geometry.coordinates;
}
