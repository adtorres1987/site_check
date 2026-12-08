/** Elección de la capa que se pinta en el mapa. */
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
