import { describe, expect, it } from "vitest";

import { readSiteFile, readUploadedGeoJson, UploadError } from "@/lib/upload";

const POLYGON = {
  type: "Polygon",
  coordinates: [
    [
      [-117.2, 34.2],
      [-117.1, 34.2],
      [-117.1, 34.3],
      [-117.2, 34.2],
    ],
  ],
};

function featureCollection(extra: Record<string, unknown> = {}) {
  return { type: "FeatureCollection", features: [{ type: "Feature", properties: {}, geometry: POLYGON }], ...extra };
}

describe("readUploadedGeoJson", () => {
  it("keeps the file text as the body sent to the API", () => {
    const text = JSON.stringify(featureCollection());

    expect(readUploadedGeoJson(text).body).toBe(text);
  });

  it("previews a FeatureCollection, a Feature or a bare geometry", () => {
    const inputs = [featureCollection(), featureCollection().features[0], POLYGON];

    for (const input of inputs) {
      expect(readUploadedGeoJson(JSON.stringify(input)).preview).toEqual(POLYGON);
    }
  });

  it("does not preview a file in another CRS (the result brings it in lon/lat)", () => {
    const text = JSON.stringify(
      featureCollection({ crs: { type: "name", properties: { name: "urn:ogc:def:crs:EPSG::2229" } } }),
    );

    expect(readUploadedGeoJson(text).preview).toBeNull();
  });

  it("previews a file that declares lon/lat", () => {
    const text = JSON.stringify(
      featureCollection({ crs: { type: "name", properties: { name: "urn:ogc:def:crs:OGC:1.3:CRS84" } } }),
    );

    expect(readUploadedGeoJson(text).preview).toEqual(POLYGON);
  });

  it("does not preview what is not a polygon, and leaves the error to the API", () => {
    const text = JSON.stringify({ type: "Point", coordinates: [-117.2, 34.2] });

    expect(readUploadedGeoJson(text).preview).toBeNull();
  });

  it("rejects text that is not JSON", () => {
    expect(() => readUploadedGeoJson("not json")).toThrow(UploadError);
  });

  it("rejects JSON that is not a GeoJSON object", () => {
    expect(() => readUploadedGeoJson("[1, 2]")).toThrow(UploadError);
    expect(() => readUploadedGeoJson('{"name": "x"}')).toThrow(UploadError);
  });
});

describe("readSiteFile", () => {
  it("reads a file into a site", async () => {
    const text = JSON.stringify(POLYGON);

    const outcome = await readSiteFile(new Blob([text]));

    expect(outcome).toEqual({ ok: true, site: { body: text, preview: POLYGON } });
  });

  it("explains why a file cannot be used", async () => {
    const outcome = await readSiteFile(new Blob(["not json"]));

    expect(outcome).toEqual({
      ok: false,
      error: { error: "InvalidRequest", message: "The file is not valid JSON." },
    });
  });
});
