import { describe, expect, it } from "vitest";

import { featureLabel, readSiteFile, readUploadedGeoJson, UploadError } from "@/lib/upload";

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

const EPSG_2229 = {
  type: "name",
  properties: { name: "urn:ogc:def:crs:EPSG::2229" },
};

function featureCollection(extra: Record<string, unknown> = {}) {
  return {
    type: "FeatureCollection",
    features: [{ type: "Feature", properties: {}, geometry: POLYGON }],
    ...extra,
  };
}

function parcel(apn: string) {
  return {
    type: "Feature",
    properties: { OBJECTID: 7, APN: apn },
    geometry: POLYGON,
  };
}

/** The only site of a file that does not have several features. */
function onlySite(text: string) {
  const options = readUploadedGeoJson(text);
  expect(options).toHaveLength(1);
  return options[0].site;
}

describe("readUploadedGeoJson", () => {
  it("keeps the file text as the body sent to the API", () => {
    const text = JSON.stringify(featureCollection());

    expect(onlySite(text).body).toBe(text);
  });

  it("previews a FeatureCollection, a Feature or a bare geometry", () => {
    const inputs = [featureCollection(), featureCollection().features[0], POLYGON];

    for (const input of inputs) {
      expect(onlySite(JSON.stringify(input)).preview).toEqual(POLYGON);
    }
  });

  it("does not preview a file in another CRS (the result brings it in lon/lat)", () => {
    const text = JSON.stringify(featureCollection({ crs: EPSG_2229 }));

    expect(onlySite(text).preview).toBeNull();
  });

  it("previews a file that declares lon/lat", () => {
    const text = JSON.stringify(
      featureCollection({
        crs: {
          type: "name",
          properties: { name: "urn:ogc:def:crs:OGC:1.3:CRS84" },
        },
      }),
    );

    expect(onlySite(text).preview).toEqual(POLYGON);
  });

  it("does not preview what is not a polygon, and leaves the error to the API", () => {
    const text = JSON.stringify({ type: "Point", coordinates: [-117.2, 34.2] });

    expect(onlySite(text).preview).toBeNull();
  });

  it("splits a FeatureCollection with several features into one site per feature", () => {
    const text = JSON.stringify({
      type: "FeatureCollection",
      features: [parcel("029915109"), parcel("029915102")],
    });

    const options = readUploadedGeoJson(text);

    expect(options.map((option) => option.label)).toEqual(["Feature 1 — APN 029915109", "Feature 2 — APN 029915102"]);
    expect(JSON.parse(options[1].site.body)).toEqual({
      type: "FeatureCollection",
      features: [parcel("029915102")],
    });
    expect(options[1].site.preview).toEqual(POLYGON);
  });

  it("keeps the file CRS in each feature it splits off (regression: 4 parcels in EPSG:2229)", () => {
    const text = JSON.stringify({
      type: "FeatureCollection",
      crs: EPSG_2229,
      features: [parcel("1"), parcel("2")],
    });

    const [first] = readUploadedGeoJson(text);

    expect(JSON.parse(first.site.body).crs).toEqual(EPSG_2229);
    expect(first.site.preview).toBeNull();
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

    expect(outcome).toEqual({
      ok: true,
      options: [{ label: "Uploaded site", site: { body: text, preview: POLYGON } }],
    });
  });

  it("explains why a file cannot be used", async () => {
    const outcome = await readSiteFile(new Blob(["not json"]));

    expect(outcome).toEqual({
      ok: false,
      error: {
        error: "InvalidRequest",
        message: "The file is not valid JSON.",
      },
    });
  });
});

describe("featureLabel", () => {
  it("prefers the APN, then a name or an id, ignoring case", () => {
    expect(featureLabel({ properties: { id: 3, Name: "North lot", apn: "0297" } }, 0)).toBe("Feature 1 — apn 0297");
    expect(featureLabel({ properties: { OBJECTID: 9, Name: "North lot" } }, 1)).toBe("Feature 2 — Name North lot");
    expect(featureLabel({ properties: { ID: 12 } }, 2)).toBe("Feature 3 — ID 12");
  });

  it("falls back to the number when no property identifies the feature", () => {
    expect(featureLabel({ properties: { OBJECTID: 9, TYPECODE: "A" } }, 0)).toBe("Feature 1");
    expect(featureLabel({ properties: null }, 1)).toBe("Feature 2");
    expect(featureLabel("not a feature", 2)).toBe("Feature 3");
  });
});
