/** Clear titles for the API errors; the details come from the server's `message`. */

const ERROR_TITLES: Readonly<Record<string, string>> = {
  InvalidGeometryError: "The polygon is not valid",
  InvalidRequest: "The file is not a valid GeoJSON polygon",
  OutOfRegionError: "The polygon is outside San Bernardino County",
  SiteTooLargeError: "The site is too large",
  SiteTooSmallError: "The site is too small",
  RequestTooLarge: "The polygon file is too large",
  LayerUnavailableError: "The reference data is not available",
  ServerUnavailable: "The analysis service is not available",
  NetworkError: "The analysis service is not available",
  GeocoderUnavailable: "The address search is not available",
  GeocoderError: "The address search is not available",
};

const GENERIC_TITLE = "Something went wrong";

/** Title of an error by its code (`error` in the API JSON). */
export function errorTitle(code: string): string {
  return ERROR_TITLES[code] ?? GENERIC_TITLE;
}
