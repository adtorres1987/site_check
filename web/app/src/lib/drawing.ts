/** Dibujo de un polígono clic a clic sobre el mapa. */
import type { FeatureCollection, LineString, Point, Polygon } from "geojson";

import type { SiteInput } from "@/lib/types";

export type LngLat = [number, number];

export const MIN_VERTICES = 3;

/** Si ya hay vértices suficientes para cerrar el polígono. */
export function canClose(vertices: readonly LngLat[]): boolean {
  return vertices.length >= MIN_VERTICES;
}

/** Cierra el anillo repitiendo el primer vértice. */
export function closePolygon(vertices: readonly LngLat[]): Polygon {
  if (!canClose(vertices)) {
    throw new Error(`A polygon needs at least ${MIN_VERTICES} vertices.`);
  }
  return { type: "Polygon", coordinates: [[...vertices, vertices[0]]] };
}

/** Vértices y línea del dibujo en curso, para verlos en el mapa. */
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

/** El polígono dibujado, listo para enviar a la API (ya está en lon/lat). */
export function siteFromPolygon(polygon: Polygon): SiteInput {
  return { body: JSON.stringify(polygon), preview: polygon };
}
