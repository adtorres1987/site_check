import { describe, expect, it } from "vitest";

import { analyzeSite, geocodeAddress, requestReport } from "@/lib/api";
import type { SiteCheckResult } from "@/lib/types";

const API_URL = "http://api.test";
const BODY = '{"type": "Polygon", "coordinates": []}';
const RESULT: SiteCheckResult = {
  schema_version: 1,
  region: "San Bernardino County, CA",
  site_area_m2: 100,
  site: { type: "Polygon", coordinates: [] },
  layers: [],
};

interface Call {
  url: string;
  init: RequestInit | undefined;
}

function fakeFetch(response: Response | Error, calls: Call[] = []): typeof fetch {
  return async (input, init) => {
    calls.push({ url: String(input), init });
    if (response instanceof Error) throw response;
    return response;
  };
}

function json(status: number, payload: unknown): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("analyzeSite", () => {
  it("posts the polygon and returns the result", async () => {
    const calls: Call[] = [];

    const outcome = await analyzeSite(BODY, { apiUrl: API_URL, fetcher: fakeFetch(json(200, RESULT), calls) });

    expect(outcome).toEqual({ ok: true, result: RESULT });
    expect(calls[0].url).toBe("http://api.test/api/analyze");
    expect(calls[0].init?.method).toBe("POST");
    expect(calls[0].init?.body).toBe(BODY);
  });

  it("returns the API error as it came", async () => {
    const error = { error: "OutOfRegionError", message: "outside" };

    const outcome = await analyzeSite(BODY, { apiUrl: API_URL, fetcher: fakeFetch(json(422, error)) });

    expect(outcome).toEqual({ ok: false, error });
  });

  it("turns a network failure into a clear error", async () => {
    const outcome = await analyzeSite(BODY, { apiUrl: API_URL, fetcher: fakeFetch(new TypeError("failed")) });

    expect(outcome).toMatchObject({ ok: false, error: { error: "NetworkError" } });
  });

  it("turns a reply that is not the API's JSON into a clear error", async () => {
    const outcome = await analyzeSite(BODY, {
      apiUrl: API_URL,
      fetcher: fakeFetch(new Response("<html>", { status: 500 })),
    });

    expect(outcome).toMatchObject({ ok: false, error: { error: "UnexpectedResponse" } });
  });

  it("rejects a result in a schema version it does not know", async () => {
    const outcome = await analyzeSite(BODY, {
      apiUrl: API_URL,
      fetcher: fakeFetch(json(200, { ...RESULT, schema_version: 2 })),
    });

    expect(outcome).toMatchObject({ ok: false, error: { error: "UnexpectedResponse" } });
  });
});

describe("requestReport", () => {
  it("asks for the PDF with the site name and keeps the server's file name", async () => {
    const calls: Call[] = [];
    const pdf = new Response("%PDF", {
      status: 200,
      headers: {
        "Content-Type": "application/pdf",
        "Content-Disposition": 'attachment; filename="site-check-APN-1.pdf"',
      },
    });

    const outcome = await requestReport(BODY, "APN 1", { apiUrl: API_URL, fetcher: fakeFetch(pdf, calls) });

    expect(calls[0].url).toBe("http://api.test/api/report?name=APN+1");
    expect(outcome.ok).toBe(true);
    if (outcome.ok) {
      expect(outcome.fileName).toBe("site-check-APN-1.pdf");
      expect(await outcome.blob.text()).toBe("%PDF");
    }
  });

  it("falls back to a default file name", async () => {
    const pdf = new Response("%PDF", { status: 200, headers: { "Content-Type": "application/pdf" } });

    const outcome = await requestReport(BODY, "", { apiUrl: API_URL, fetcher: fakeFetch(pdf) });

    expect(outcome).toMatchObject({ ok: true, fileName: "site-check.pdf" });
  });

  it("returns the API error as it came", async () => {
    const error = { error: "InvalidGeometryError", message: "bad" };

    const outcome = await requestReport(BODY, "", { apiUrl: API_URL, fetcher: fakeFetch(json(400, error)) });

    expect(outcome).toEqual({ ok: false, error });
  });
});

describe("geocodeAddress", () => {
  const MATCH = { address: "385 N ARROWHEAD AVE, SAN BERNARDINO, CA, 92415", lon: -117.29, lat: 34.11 };

  it("asks the API for the address and returns its matches", async () => {
    const calls: Call[] = [];

    const outcome = await geocodeAddress("385 N Arrowhead Ave", {
      apiUrl: API_URL,
      fetcher: fakeFetch(json(200, { matches: [MATCH] }), calls),
    });

    expect(outcome).toEqual({ ok: true, matches: [MATCH] });
    expect(calls[0].url).toBe(`${API_URL}/api/geocode?address=385+N+Arrowhead+Ave`);
    expect(calls[0].init?.method ?? "GET").toBe("GET");
  });

  it("returns the API error", async () => {
    const error = { error: "GeocoderUnavailable", message: "down" };

    const outcome = await geocodeAddress("x", { apiUrl: API_URL, fetcher: fakeFetch(json(503, error)) });

    expect(outcome).toEqual({ ok: false, error });
  });

  it("explains a network failure", async () => {
    const outcome = await geocodeAddress("x", { apiUrl: API_URL, fetcher: fakeFetch(new TypeError("offline")) });

    expect(outcome.ok).toBe(false);
  });

  it("rejects a reply in an unknown format", async () => {
    const outcome = await geocodeAddress("x", { apiUrl: API_URL, fetcher: fakeFetch(json(200, { nope: 1 })) });

    expect(outcome).toMatchObject({ ok: false, error: { error: "UnexpectedResponse" } });
  });
});
