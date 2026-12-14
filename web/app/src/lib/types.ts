/**
 * JSON format of the analysis (version 1), as written by
 * `site_check_core.serialize.result_to_dict` and returned by the API.
 */
import type { MultiPolygon, Polygon } from "geojson";

export type SiteGeometry = Polygon | MultiPolygon;

export const RESULT_SCHEMA_VERSION = 1;

/** Part of the site that falls in a hazard class of a layer. */
export interface HazardClassShare {
  hazard_class: string;
  area_m2: number;
  pct: number;
  /** In EPSG:4326; `null` for "No data", which is not drawn. */
  geometry: SiteGeometry | null;
}

/** Result of a reference layer, with its source and date. */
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

/** A city (or the unincorporated area) and the part of the site that falls in it. */
export interface Jurisdiction {
  name: string;
  area_m2: number;
  pct: number;
}

export interface SiteCheckResult {
  schema_version: number;
  region: string;
  site_area_m2: number;
  /** The validated site, in EPSG:4326. */
  site: SiteGeometry;
  layers: LayerResult[];
  /** Every city of the site, unfiltered; missing in APIs older than task 2.9. */
  jurisdictions?: Jurisdiction[];
}

/** API error: the same format as the SITECHECK service. */
export interface ApiErrorBody {
  error: string;
  message: string;
}

/** A site ready to send: the GeoJSON as is and, when possible, its preview. */
export interface SiteInput {
  body: string;
  /** In EPSG:4326; `null` if the file is in another CRS. */
  preview: SiteGeometry | null;
}

/** An address found by `GET /api/geocode`, in EPSG:4326. */
export interface AddressMatch {
  address: string;
  lon: number;
  lat: number;
}
