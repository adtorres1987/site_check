/** Fuentes y capas de MapLibre para el terreno, sus zonas y el dibujo en curso. */
import type { FeatureCollection, Geometry } from "geojson";
import type { GeoJSONSource, Map as MapLibreMap } from "maplibre-gl";

export const SOURCES = { zones: "zones", site: "site", draft: "draft" } as const;
export type SourceId = (typeof SOURCES)[keyof typeof SOURCES];

const SITE_COLOR = "#111111";
const DRAFT_COLOR = "#1f6feb";
const ZONE_OPACITY = 0.6;
const SITE_LINE_WIDTH = 2.5;
const DRAFT_LINE_WIDTH = 2;
const DRAFT_DASH: number[] = [2, 1];
const VERTEX_RADIUS = 4;

export const EMPTY_COLLECTION: FeatureCollection = { type: "FeatureCollection", features: [] };

/** Añade las fuentes vacías y sus capas, en orden: zonas, contorno del terreno, dibujo. */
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
  map.addLayer({
    id: "draft-line",
    type: "line",
    source: SOURCES.draft,
    paint: { "line-color": DRAFT_COLOR, "line-width": DRAFT_LINE_WIDTH, "line-dasharray": DRAFT_DASH },
  });
  map.addLayer({
    id: "draft-vertices",
    type: "circle",
    source: SOURCES.draft,
    filter: ["==", ["geometry-type"], "Point"],
    paint: { "circle-color": DRAFT_COLOR, "circle-radius": VERTEX_RADIUS },
  });
}

/** Reemplaza los datos de una fuente; `null` la vacía. */
export function setSourceData(map: MapLibreMap, id: SourceId, data: FeatureCollection | Geometry | null): void {
  const source = map.getSource<GeoJSONSource>(id);
  source?.setData(data ?? EMPTY_COLLECTION);
}
