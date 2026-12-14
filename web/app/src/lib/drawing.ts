/**
 * Drawing the site on the map with Mapbox GL Draw, the same tool geojson.io uses.
 *
 * Draw closes the polygon itself (click on the first vertex, double-click on the last one or Enter), so a
 * last click near the first vertex no longer adds a tiny self-crossing loop. These helpers are pure: the
 * Draw control lives in `hooks/useDrawControl.ts`.
 */
import type { CircleLayerSpecification, FillLayerSpecification, LineLayerSpecification } from "maplibre-gl";
import type { Feature, FeatureCollection, Polygon } from "geojson";

import type { SiteInput } from "@/lib/types";

export type LngLat = [number, number];

export const MIN_VERTICES = 3;

/** Draw mode names used by the app. */
export const DRAW_MODES = { drawPolygon: "draw_polygon", simpleSelect: "simple_select" } as const;

/** Map events fired by Draw. */
export const DRAW_EVENTS = { create: "draw.create", modeChange: "draw.modechange", render: "draw.render" } as const;

/** While drawing, Draw's ring holds the vertex under the cursor and the closing vertex after the placed ones. */
const NON_PLACED_RING_VERTICES = 2;

const DRAFT_COLOR = "#1f6feb";
const DRAFT_FILL_OPACITY = 0.1;
const DRAFT_LINE_WIDTH = 2;
const DRAFT_DASH: number[] = [2, 1];
const VERTEX_RADIUS = 5;
const VERTEX_STROKE_COLOR = "#ffffff";
const VERTEX_STROKE_WIDTH = 1.5;

/** A Draw style: a MapLibre layer without a source (Draw adds its own). */
export type DrawStyle =
  | Omit<FillLayerSpecification, "source">
  | Omit<LineLayerSpecification, "source">
  | Omit<CircleLayerSpecification, "source">;

/** Draw's layers with the colors of the drawing in progress (its default theme does not suit MapLibre). */
export const DRAW_STYLES: readonly DrawStyle[] = [
  {
    id: "draw-polygon-fill",
    type: "fill",
    filter: ["==", "$type", "Polygon"],
    paint: { "fill-color": DRAFT_COLOR, "fill-opacity": DRAFT_FILL_OPACITY },
  },
  {
    // Draw shows the polygon as a line while it has only two vertices.
    id: "draw-outline",
    type: "line",
    filter: ["any", ["==", "$type", "LineString"], ["==", "$type", "Polygon"]],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": DRAFT_COLOR, "line-width": DRAFT_LINE_WIDTH, "line-dasharray": DRAFT_DASH },
  },
  {
    id: "draw-vertices",
    type: "circle",
    filter: ["all", ["==", "$type", "Point"], ["==", "meta", "vertex"]],
    paint: {
      "circle-color": DRAFT_COLOR,
      "circle-radius": VERTEX_RADIUS,
      "circle-stroke-color": VERTEX_STROKE_COLOR,
      "circle-stroke-width": VERTEX_STROKE_WIDTH,
    },
  },
];

/** Vertices the user has placed so far, from what Draw holds while drawing. */
export function placedVertexCount(drawn: FeatureCollection): number {
  const polygon = drawnPolygon(drawn.features);
  const ring = polygon?.coordinates[0] ?? [];
  return Math.max(ring.length - NON_PLACED_RING_VERTICES, 0);
}

/** The polygon Draw created, or `null` if there is none. */
export function drawnPolygon(features: readonly Feature[]): Polygon | null {
  const found = features.find((feature): feature is Feature<Polygon> => feature.geometry.type === "Polygon");
  return found?.geometry ?? null;
}

/** The drawn polygon, ready to send to the API (already in lon/lat). */
export function siteFromPolygon(polygon: Polygon): SiteInput {
  return { body: JSON.stringify(polygon), preview: polygon };
}
