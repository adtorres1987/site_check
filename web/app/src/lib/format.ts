/** Formatting of numbers, dates and cities for the result panel. */
import type { Jurisdiction } from "@/lib/types";

const SQUARE_METERS_PER_ACRE = 4046.8564224;
const PCT_DECIMALS = 2;
const ACRE_DECIMALS = 2;
const ISO_DATE_LENGTH = "YYYY-MM-DD".length;
const CITY_PCT_DECIMALS = 1;
/** The same threshold as `settings.MIN_CITY_SHARE_PCT`: less is usually data misalignment. */
const MIN_CITY_SHARE_PCT = 1;

/** Percentage with two decimals, as in the PDF. */
export function formatPct(pct: number): string {
  return `${pct.toFixed(PCT_DECIMALS)} %`;
}

/** Area in acres, the usual unit for parcels in California. */
export function formatAcres(areaM2: number): string {
  return `${(areaM2 / SQUARE_METERS_PER_ACRE).toFixed(ACRE_DECIMALS)} ac`;
}

/** Date (without time) of an ISO 8601 timestamp. */
export function formatDate(isoTimestamp: string): string {
  return isoTimestamp.slice(0, ISO_DATE_LENGTH);
}

/**
 * The site's cities, as in the PDF: "Fontana (80.0%), Rialto (20.0%)".
 * Cities under 1 % are left out; a single city has no percentage. "" if there are none.
 */
export function formatCities(jurisdictions: Jurisdiction[] | undefined): string {
  const named = (jurisdictions ?? []).filter((city) => city.pct >= MIN_CITY_SHARE_PCT);
  if (named.length === 1) return named[0].name;
  return named.map((city) => `${city.name} (${city.pct.toFixed(CITY_PCT_DECIMALS)}%)`).join(", ");
}
