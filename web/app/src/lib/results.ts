/** Elección de la capa que se pinta en el mapa y de dónde va la nota de las capas de fuego. */
import type { LayerResult, SiteCheckResult } from "@/lib/types";

/**
 * La capa elegida por el usuario o, si no hay, la primera con zonas que dibujar.
 *
 * @param result Resultado del análisis (o `null` si aún no hay).
 * @param layerId Capa elegida, que puede no existir en este resultado.
 */
export function selectLayer(result: SiteCheckResult | null, layerId: string | null): LayerResult | null {
  if (result === null) return null;
  const chosen = result.layers.find((layer) => layer.layer_id === layerId);
  const withZones = result.layers.find((layer) => layer.classes.some((share) => share.geometry !== null));
  return chosen ?? withZones ?? result.layers[0] ?? null;
}

/** Las dos capas de fuego de CAL FIRE: zona estatal (SRA) y zona local (LRA). */
const FIRE_LAYER_IDS = ["fhsz_sra", "fhsz_lra"];

/**
 * La capa antes de la cual se explica por qué hay dos capas de fuego, o `null`
 * si el resultado no trae las dos.
 */
export function fireNoticeLayerId(result: SiteCheckResult): string | null {
  const ids = result.layers.map((layer) => layer.layer_id);
  if (!FIRE_LAYER_IDS.every((id) => ids.includes(id))) return null;
  return ids.find((id) => FIRE_LAYER_IDS.includes(id)) ?? null;
}
