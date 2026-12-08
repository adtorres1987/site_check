/** Utilidades geométricas mínimas para encuadrar el mapa. */
import type { MultiLineString, Position } from "geojson";

import type { SiteGeometry } from "@/lib/types";

export type Bounds = [[number, number], [number, number]];

/** Rectángulo [[oeste, sur], [este, norte]] que contiene la geometría. */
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
 * Los anillos de la geometría como líneas. MapLibre descarta los anillos de
 * área nula (un "moño" que se cruza a sí mismo), así que el contorno se dibuja
 * con líneas para que el usuario vea siempre lo que subió.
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
