/** Client of the Site Check API (`web/api/`). */
import { RESULT_SCHEMA_VERSION, type AddressMatch, type ApiErrorBody, type SiteCheckResult } from "@/lib/types";

export const DEFAULT_REPORT_FILE_NAME = "site-check.pdf";
const FILE_NAME_PATTERN = /filename="([^"]+)"/;

export interface ApiOptions {
  apiUrl: string;
  /** For the tests; by default, the browser's `fetch`. */
  fetcher?: typeof fetch;
}

export type AnalyzeOutcome = { ok: true; result: SiteCheckResult } | { ok: false; error: ApiErrorBody };

export type ReportOutcome = { ok: true; blob: Blob; fileName: string } | { ok: false; error: ApiErrorBody };

export type GeocodeOutcome = { ok: true; matches: AddressMatch[] } | { ok: false; error: ApiErrorBody };

/** Ask for the site analysis (`POST /api/analyze`). It never throws: failures come in `error`. */
export async function analyzeSite(body: string, options: ApiOptions): Promise<AnalyzeOutcome> {
  const response = await post(`${options.apiUrl}/api/analyze`, body, options);
  if (!(response instanceof Response)) return { ok: false, error: response };
  if (!response.ok) return { ok: false, error: await errorOf(response) };
  const result = await jsonOrNull(response);
  if (!isResult(result)) {
    return { ok: false, error: unexpected("The analysis came back in a format this page does not know.") };
  }
  return { ok: true, result };
}

/** Ask for the site PDF (`POST /api/report`), titled with `siteName`. It never throws. */
export async function requestReport(body: string, siteName: string, options: ApiOptions): Promise<ReportOutcome> {
  const query = new URLSearchParams({ name: siteName });
  const response = await post(`${options.apiUrl}/api/report?${query}`, body, options);
  if (!(response instanceof Response)) return { ok: false, error: response };
  if (!response.ok) return { ok: false, error: await errorOf(response) };
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const fileName = FILE_NAME_PATTERN.exec(disposition)?.[1] ?? DEFAULT_REPORT_FILE_NAME;
  return { ok: true, blob: await response.blob(), fileName };
}

/** Search an address (`GET /api/geocode`): up to 5 positions. It never throws. */
export async function geocodeAddress(address: string, options: ApiOptions): Promise<GeocodeOutcome> {
  const query = new URLSearchParams({ address });
  const response = await send(`${options.apiUrl}/api/geocode?${query}`, undefined, options);
  if (!(response instanceof Response)) return { ok: false, error: response };
  if (!response.ok) return { ok: false, error: await errorOf(response) };
  const payload = (await jsonOrNull(response)) as { matches?: unknown } | null;
  if (!Array.isArray(payload?.matches)) {
    return { ok: false, error: unexpected("The address search came back in a format this page does not know.") };
  }
  return { ok: true, matches: payload.matches as AddressMatch[] };
}

function post(url: string, body: string, options: ApiOptions): Promise<Response | ApiErrorBody> {
  return send(url, { method: "POST", body, headers: { "Content-Type": "application/json" } }, options);
}

async function send(url: string, init: RequestInit | undefined, options: ApiOptions): Promise<Response | ApiErrorBody> {
  const fetcher = options.fetcher ?? fetch;
  try {
    return await fetcher(url, init);
  } catch {
    return {
      error: "NetworkError",
      message: "Could not reach the Site Check API. Check your connection and try again.",
    };
  }
}

async function errorOf(response: Response): Promise<ApiErrorBody> {
  const payload = await jsonOrNull(response);
  if (isErrorBody(payload)) return payload;
  return unexpected(`The API replied with status ${response.status}.`);
}

async function jsonOrNull(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function unexpected(message: string): ApiErrorBody {
  return { error: "UnexpectedResponse", message };
}

function isErrorBody(value: unknown): value is ApiErrorBody {
  const candidate = value as Partial<ApiErrorBody> | null;
  return typeof candidate?.error === "string" && typeof candidate.message === "string";
}

function isResult(value: unknown): value is SiteCheckResult {
  const candidate = value as Partial<SiteCheckResult> | null;
  return candidate?.schema_version === RESULT_SCHEMA_VERSION && Array.isArray(candidate.layers);
}
