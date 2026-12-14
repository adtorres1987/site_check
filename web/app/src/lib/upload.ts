/**
 * Reading a GeoJSON file uploaded by the user.
 *
 * It only checks that it is a GeoJSON object: the API validates the polygon
 * with the core, so the error message is the same everywhere.
 * If the file has several features (e.g. several parcels), they are split into
 * options so the user chooses which one to analyze: the API analyzes a single site.
 */
import type { ApiErrorBody, SiteGeometry, SiteInput } from "@/lib/types";

const LON_LAT_CRS_NAMES = ["CRS84", "EPSG::4326", "EPSG:4326"];
const POLYGON_TYPES = new Set(["Polygon", "MultiPolygon"]);
/** Properties that identify a feature in the list, by order of preference (case-insensitive). */
const LABEL_PROPERTIES = ["apn", "parcel", "name", "title", "label", "id"];

export class UploadError extends Error {}

type JsonObject = Record<string, unknown>;

/** A feature of the file, ready to be chosen as the site. */
export interface SiteOption {
  label: string;
  site: SiteInput;
}

export type FileOutcome = { ok: true; options: SiteOption[] } | { ok: false; error: ApiErrorBody };

/**
 * Read an uploaded file. It never throws for a bad file: the reason comes in `error`.
 *
 * @param file File chosen by the user.
 * @returns One option per site: a single one except in a FeatureCollection with several features.
 */
export async function readSiteFile(file: Blob): Promise<FileOutcome> {
  const text = await file.text();
  try {
    return { ok: true, options: readUploadedGeoJson(text) };
  } catch (error) {
    if (!(error instanceof UploadError)) throw error;
    return {
      ok: false,
      error: { error: "InvalidRequest", message: error.message },
    };
  }
}

/**
 * Prepare a file to send it to the API.
 *
 * @param text Content of the file.
 * @returns The sites in the file. With a single site, the body is the text as
 *   is; with several features, each goes in its own FeatureCollection with the
 *   file's `crs`. The preview is in lon/lat or `null`.
 * @throws UploadError If it is not a GeoJSON object.
 */
export function readUploadedGeoJson(text: string): SiteOption[] {
  const data = parseObject(text);
  if (typeof data.type !== "string") {
    throw new UploadError("The file is not GeoJSON: it has no 'type'.");
  }
  const features = data.type === "FeatureCollection" && Array.isArray(data.features) ? data.features : [];
  if (features.length > 1) {
    return features.map((feature, index) => featureOption(data, feature, index));
  }
  return [
    {
      label: "Uploaded site",
      site: { body: text, preview: previewOf(data, data) },
    },
  ];
}

function featureOption(collection: JsonObject, feature: unknown, index: number): SiteOption {
  const single: JsonObject = { type: "FeatureCollection", features: [feature] };
  if (collection.crs !== undefined) single.crs = collection.crs;
  const site = {
    body: JSON.stringify(single),
    preview: previewOf(collection, feature),
  };
  return { label: featureLabel(feature, index), site };
}

/**
 * "Feature 2 — APN 029915102": the number and, if there is one, the first
 * property found in `LABEL_PROPERTIES`.
 */
export function featureLabel(feature: unknown, index: number): string {
  const number = `Feature ${index + 1}`;
  const properties = isObject(feature) && isObject(feature.properties) ? feature.properties : {};
  for (const wanted of LABEL_PROPERTIES) {
    const key = Object.keys(properties).find((name) => name.toLowerCase() === wanted);
    const value = key === undefined ? undefined : properties[key];
    if (typeof value === "string" || typeof value === "number") {
      return `${number} — ${key} ${value}`;
    }
  }
  return number;
}

function parseObject(text: string): JsonObject {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    throw new UploadError("The file is not valid JSON.");
  }
  if (!isObject(data)) {
    throw new UploadError("The file is not a GeoJSON object.");
  }
  return data;
}

/** Preview of `part` if the file (`file`) is in lon/lat. */
function previewOf(file: JsonObject, part: unknown): SiteGeometry | null {
  return isLonLat(file) && isObject(part) ? polygonOf(part) : null;
}

function isLonLat(data: JsonObject): boolean {
  const crs = data.crs;
  if (!isObject(crs) || !isObject(crs.properties)) return true;
  const name = String(crs.properties.name ?? "");
  return LON_LAT_CRS_NAMES.some((suffix) => name.endsWith(suffix));
}

function polygonOf(data: JsonObject): SiteGeometry | null {
  if (data.type === "FeatureCollection") {
    const features = Array.isArray(data.features) ? data.features : [];
    return features.length === 1 && isObject(features[0]) ? polygonOf(features[0]) : null;
  }
  if (data.type === "Feature") {
    return isObject(data.geometry) ? polygonOf(data.geometry) : null;
  }
  return POLYGON_TYPES.has(String(data.type)) ? (data as unknown as SiteGeometry) : null;
}

function isObject(value: unknown): value is JsonObject {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
