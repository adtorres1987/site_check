/**
 * Lectura de un archivo GeoJSON subido por el usuario.
 *
 * Solo comprueba que sea un objeto GeoJSON: la validación del polígono la hace
 * la API con el núcleo, para que el mensaje de error sea el mismo en todas partes.
 */
import type { ApiErrorBody, SiteGeometry, SiteInput } from "@/lib/types";

const LON_LAT_CRS_NAMES = ["CRS84", "EPSG::4326", "EPSG:4326"];
const POLYGON_TYPES = new Set(["Polygon", "MultiPolygon"]);

export class UploadError extends Error {}

type JsonObject = Record<string, unknown>;

export type FileOutcome = { ok: true; site: SiteInput } | { ok: false; error: ApiErrorBody };

/**
 * Lee un archivo subido. Nunca lanza por un archivo malo: el motivo viene en `error`.
 *
 * @param file Archivo elegido por el usuario.
 */
export async function readSiteFile(file: Blob): Promise<FileOutcome> {
  const text = await file.text();
  try {
    return { ok: true, site: readUploadedGeoJson(text) };
  } catch (error) {
    if (!(error instanceof UploadError)) throw error;
    return { ok: false, error: { error: "InvalidRequest", message: error.message } };
  }
}

/**
 * Prepara un archivo para enviarlo a la API.
 *
 * @param text Contenido del archivo.
 * @returns El texto tal cual (la API respeta su `crs`) y una vista previa en lon/lat.
 * @throws UploadError Si no es un objeto GeoJSON.
 */
export function readUploadedGeoJson(text: string): SiteInput {
  const data = parseObject(text);
  if (typeof data.type !== "string") {
    throw new UploadError("The file is not GeoJSON: it has no 'type'.");
  }
  return { body: text, preview: isLonLat(data) ? polygonOf(data) : null };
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
