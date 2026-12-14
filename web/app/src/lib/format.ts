/** Formato de números, fechas y ciudades para el panel de resultados. */
import type { Jurisdiction } from "@/lib/types";

const SQUARE_METERS_PER_ACRE = 4046.8564224;
const PCT_DECIMALS = 2;
const ACRE_DECIMALS = 2;
const ISO_DATE_LENGTH = "YYYY-MM-DD".length;
const CITY_PCT_DECIMALS = 1;
/** El mismo umbral que `settings.MIN_CITY_SHARE_PCT`: lo menor suele ser desalineación de los datos. */
const MIN_CITY_SHARE_PCT = 1;

/** Porcentaje con dos decimales, como en el PDF. */
export function formatPct(pct: number): string {
  return `${pct.toFixed(PCT_DECIMALS)} %`;
}

/** Área en acres, la unidad habitual de las parcelas en California. */
export function formatAcres(areaM2: number): string {
  return `${(areaM2 / SQUARE_METERS_PER_ACRE).toFixed(ACRE_DECIMALS)} ac`;
}

/** Fecha (sin hora) de una marca ISO 8601. */
export function formatDate(isoTimestamp: string): string {
  return isoTimestamp.slice(0, ISO_DATE_LENGTH);
}

/**
 * Las ciudades del terreno, como en el PDF: "Fontana (80.0%), Rialto (20.0%)".
 * Omite las de menos de 1 %; con una sola, va sin porcentaje. "" si no hay ninguna.
 */
export function formatCities(jurisdictions: Jurisdiction[] | undefined): string {
  const named = (jurisdictions ?? []).filter((city) => city.pct >= MIN_CITY_SHARE_PCT);
  if (named.length === 1) return named[0].name;
  return named.map((city) => `${city.name} (${city.pct.toFixed(CITY_PCT_DECIMALS)}%)`).join(", ");
}
