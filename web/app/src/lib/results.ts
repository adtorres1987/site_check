/** Choice of the layer painted on the map and of where the fire layers note goes. */
import type { LayerResult, SiteCheckResult } from "@/lib/types";

/**
 * The layer the user chose or, if none, the first one with zones to draw.
 *
 * @param result Analysis result (or `null` if there is none yet).
 * @param layerId Chosen layer, which may not exist in this result.
 */
export function selectLayer(result: SiteCheckResult | null, layerId: string | null): LayerResult | null {
  if (result === null) return null;
  const chosen = result.layers.find((layer) => layer.layer_id === layerId);
  const withZones = result.layers.find((layer) => layer.classes.some((share) => share.geometry !== null));
  return chosen ?? withZones ?? result.layers[0] ?? null;
}

/** The two CAL FIRE fire layers: state area (SRA) and local area (LRA). */
const FIRE_LAYER_IDS = ["fhsz_sra", "fhsz_lra"];

/**
 * The layer before which the two fire layers are explained, or `null`
 * if the result does not have both.
 */
export function fireNoticeLayerId(result: SiteCheckResult): string | null {
  const ids = result.layers.map((layer) => layer.layer_id);
  if (!FIRE_LAYER_IDS.every((id) => ids.includes(id))) return null;
  return ids.find((id) => FIRE_LAYER_IDS.includes(id)) ?? null;
}
