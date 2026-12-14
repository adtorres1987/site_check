/** Configuración de la página; las URL se pueden cambiar con variables de entorno. */
import type { LngLat } from "@/lib/drawing";

/** API de `web/api/` (el servicio `api` de `docker-compose.yml`). */
export const API_URL = process.env.NEXT_PUBLIC_SITE_CHECK_API_URL ?? "http://localhost:8090";

/** Mapa base vectorial sin clave (OpenFreeMap). */
export const MAP_STYLE_URL =
  process.env.NEXT_PUBLIC_MAP_STYLE_URL ?? "https://tiles.openfreemap.org/styles/positron";

/** Centro aproximado del condado de San Bernardino. */
export const INITIAL_CENTER: LngLat = [-116.18, 34.84];
export const INITIAL_ZOOM = 7;
export const FIT_PADDING_PX = 60;
export const MAX_FIT_ZOOM = 17;
/** Zoom al centrar el mapa en una dirección: se ven la parcela y las calles cercanas. */
export const ADDRESS_ZOOM = 17;

export const NOTICES = [
  "'No data' means a layer does not cover that part of the site. It does not mean there is no risk.",
  "Areas are computed in EPSG:3310 (California Albers). This is a screening tool and does not " +
    "replace official determinations by the agencies that publish the data.",
] as const;

/** El mismo texto que `FIRE_LAYERS_NOTICE` en `site_check_core.report`. */
export const FIRE_LAYERS_NOTICE =
  "Why two fire layers? CAL FIRE maps fire hazard separately for the State Responsibility Area " +
  "(SRA), where the state is responsible for wildfire protection, and for the Local " +
  "Responsibility Area (LRA), where a city or the county is. They cover different land, not " +
  "different years: each part of a site falls in one or the other, so the layer that does not " +
  "apply shows 'No data'. Federal land is in neither.";
