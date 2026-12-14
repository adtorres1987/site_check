/**
 * Lectura de un archivo GeoJSON subido por el usuario.
 *
 * Solo comprueba que sea un objeto GeoJSON: la validación del polígono la hace
 * la API con el núcleo, para que el mensaje de error sea el mismo en todas partes.
 * Si el archivo trae varios features (p. ej. varias parcelas), se separa en
 * opciones para que el usuario elija cuál analizar: la API analiza un solo terreno.
 */
import type { ApiErrorBody, SiteGeometry, SiteInput } from "@/lib/types";

const LON_LAT_CRS_NAMES = ["CRS84", "EPSG::4326", "EPSG:4326"];
const POLYGON_TYPES = new Set(["Polygon", "MultiPolygon"]);
/** Propiedades que identifican un feature en la lista, por orden de preferencia (sin mayúsculas). */
const LABEL_PROPERTIES = ["apn", "parcel", "name", "title", "label", "id"];

export class UploadError extends Error {}

type JsonObject = Record<string, unknown>;

/** Un feature del archivo, listo para elegirlo como terreno. */
export interface SiteOption {
  label: string;
  site: SiteInput;
}

export type FileOutcome = { ok: true; options: SiteOption[] } | { ok: false; error: ApiErrorBody };

/**
 * Lee un archivo subido. Nunca lanza por un archivo malo: el motivo viene en `error`.
 *
 * @param file Archivo elegido por el usuario.
 * @returns Una opción por terreno: una sola salvo en un FeatureCollection con varios features.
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
 * Prepara un archivo para enviarlo a la API.
 *
 * @param text Contenido del archivo.
 * @returns Los terrenos del archivo. Con un solo terreno, el cuerpo es el texto tal
 *   cual; con varios features, cada uno va en su propio FeatureCollection con el
 *   `crs` del archivo. La vista previa va en lon/lat o es `null`.
 * @throws UploadError Si no es un objeto GeoJSON.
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
 * "Feature 2 — APN 029915102": el número y, si la hay, la primera propiedad
 * reconocida de `LABEL_PROPERTIES`.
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

/** Vista previa de `part` si el archivo (`file`) va en lon/lat. */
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
