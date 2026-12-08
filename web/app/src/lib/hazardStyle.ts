/**
 * Colores de las clases de riesgo: los mismos que el PDF
 * (`CLASS_COLORS` y `FALLBACK_COLORS` en `core/site_check_core/report.py`).
 */
import type { Feature, FeatureCollection } from "geojson";

import type { LayerResult, SiteGeometry } from "@/lib/types";

export const NO_DATA_CLASS = "No data";

export const CLASS_COLORS: Readonly<Record<string, string>> = {
  Moderate: "#f2d14a",
  High: "#f28c29",
  "Very High": "#b3172b",
  NonWildland: "#bfbfbf",
  A: "#4d8cd9",
  AE: "#2666bf",
  AH: "#66a6e6",
  AO: "#8cbff2",
  X: "#cce6fa",
  D: "#d1ccbd",
  [NO_DATA_CLASS]: "#ededed",
};

const FALLBACK_COLORS = ["#73a673", "#9973b3", "#d9a680"] as const;

export interface ClassProperties {
  hazard_class: string;
  color: string;
}

/** Color fijo de una clase conocida, o uno de reserva según su posición. */
export function classColor(hazardClass: string, index: number): string {
  return CLASS_COLORS[hazardClass] ?? FALLBACK_COLORS[index % FALLBACK_COLORS.length];
}

/** Las zonas de una capa como entidades con su color, para pintarlas en el mapa. */
export function classFeatures(layer: LayerResult): FeatureCollection<SiteGeometry, ClassProperties> {
  const features: Feature<SiteGeometry, ClassProperties>[] = [];
  layer.classes.forEach((share, index) => {
    if (share.geometry === null) return;
    features.push({
      type: "Feature",
      properties: { hazard_class: share.hazard_class, color: classColor(share.hazard_class, index) },
      geometry: share.geometry,
    });
  });
  return { type: "FeatureCollection", features };
}
