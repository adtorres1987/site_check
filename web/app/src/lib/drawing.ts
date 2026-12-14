/** Drawing a polygon click by click on the map. */
import type { FeatureCollection, LineString, Point, Polygon } from "geojson";

import type { SiteInput } from "@/lib/types";

export type LngLat = [number, number];

export const MIN_VERTICES = 3;

/** Whether there are enough vertices to close the polygon. */
export function canClose(vertices: readonly LngLat[]): boolean {
  return vertices.length >= MIN_VERTICES;
}

/** Close the ring by repeating the first vertex. */
export function closePolygon(vertices: readonly LngLat[]): Polygon {
  if (!canClose(vertices)) {
    throw new Error(`A polygon needs at least ${MIN_VERTICES} vertices.`);
  }
  return { type: "Polygon", coordinates: [[...vertices, vertices[0]]] };
}

/** Vertices and line of the drawing in progress, to show them on the map. */
export function draftFeatures(vertices: readonly LngLat[]): FeatureCollection<Point | LineString> {
  const points = vertices.map((vertex) => ({
    type: "Feature" as const,
    properties: {},
    geometry: { type: "Point" as const, coordinates: vertex },
  }));
  if (vertices.length < 2) {
    return { type: "FeatureCollection", features: points };
  }
  const line = {
    type: "Feature" as const,
    properties: {},
    geometry: { type: "LineString" as const, coordinates: [...vertices] },
  };
  return { type: "FeatureCollection", features: [...points, line] };
}

/** The drawn polygon, ready to send to the API (already in lon/lat). */
export function siteFromPolygon(polygon: Polygon): SiteInput {
  return { body: JSON.stringify(polygon), preview: polygon };
}
