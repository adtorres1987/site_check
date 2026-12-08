/** Formato de números y fechas para el panel de resultados. */

const SQUARE_METERS_PER_ACRE = 4046.8564224;
const PCT_DECIMALS = 2;
const ACRE_DECIMALS = 2;
const ISO_DATE_LENGTH = "YYYY-MM-DD".length;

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
