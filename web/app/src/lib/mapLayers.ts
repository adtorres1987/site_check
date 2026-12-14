/** MapLibre sources and layers for the site and its zones (the drawing in progress is Draw's, see `drawing.ts`). */
import type { FeatureCollection, Geometry } from "geojson";
import type { GeoJSONSource, Map as MapLibreMap } from "maplibre-gl";

export const SOURCES = { zones: "zones", site: "site" } as const;
export type SourceId = (typeof SOURCES)[keyof typeof SOURCES];

const SITE_COLOR = "#111111";
const ZONE_OPACITY = 0.6;
const SITE_LINE_WIDTH = 2.5;

export const EMPTY_COLLECTION: FeatureCollection = { type: "FeatureCollection", features: [] };

/** Add the empty sources and their layers, in order: zones, then the site outline. */
export function addSiteCheckLayers(map: MapLibreMap): void {
  for (const id of Object.values(SOURCES)) {
    map.addSource(id, { type: "geojson", data: EMPTY_COLLECTION });
  }
  map.addLayer({
    id: "zones-fill",
    type: "fill",
    source: SOURCES.zones,
    paint: { "fill-color": ["get", "color"], "fill-opacity": ZONE_OPACITY },
  });
  map.addLayer({
    id: "site-outline",
    type: "line",
    source: SOURCES.site,
    paint: { "line-color": SITE_COLOR, "line-width": SITE_LINE_WIDTH },
  });
}

/** Replace the data of a source; `null` empties it. */
export function setSourceData(map: MapLibreMap, id: SourceId, data: FeatureCollection | Geometry | null): void {
  const source = map.getSource<GeoJSONSource>(id);
  source?.setData(data ?? EMPTY_COLLECTION);
}
