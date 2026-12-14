/**
 * Formato JSON del análisis (versión 1), tal como lo escribe
 * `site_check_core.serialize.result_to_dict` y lo devuelve la API.
 */
import type { MultiPolygon, Polygon } from "geojson";

export type SiteGeometry = Polygon | MultiPolygon;

export const RESULT_SCHEMA_VERSION = 1;

/** Parte del terreno que cae en una clase de riesgo de una capa. */
export interface HazardClassShare {
  hazard_class: string;
  area_m2: number;
  pct: number;
  /** En EPSG:4326; `null` en "No data", que no se dibuja. */
  geometry: SiteGeometry | null;
}

/** Resultado de una capa de referencia, con su fuente y fecha. */
export interface LayerResult {
  layer_id: string;
  title: string;
  publisher: string;
  status: string;
  notes: string;
  source_url: string;
  info_url: string;
  downloaded_at: string;
  classes: HazardClassShare[];
}

/** Una ciudad (o la zona no incorporada) y la parte del terreno que cae en ella. */
export interface Jurisdiction {
  name: string;
  area_m2: number;
  pct: number;
}

export interface SiteCheckResult {
  schema_version: number;
  region: string;
  site_area_m2: number;
  /** El terreno ya validado, en EPSG:4326. */
  site: SiteGeometry;
  layers: LayerResult[];
  /** Todas las ciudades del terreno, sin filtrar; falta en APIs anteriores a la tarea 2.9. */
  jurisdictions?: Jurisdiction[];
}

/** Error de la API: el mismo formato que el servicio SITECHECK. */
export interface ApiErrorBody {
  error: string;
  message: string;
}

/** Terreno listo para enviar: el GeoJSON tal cual y, si se puede, su vista previa. */
export interface SiteInput {
  body: string;
  /** En EPSG:4326; `null` si el archivo viene en otro CRS. */
  preview: SiteGeometry | null;
}

/** Una dirección encontrada por `GET /api/geocode`, en EPSG:4326. */
export interface AddressMatch {
  address: string;
  lon: number;
  lat: number;
}
