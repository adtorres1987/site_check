import { describe, expect, it } from "vitest";

import { errorTitle } from "@/lib/errors";

describe("errorTitle", () => {
  it("names the problem in plain words", () => {
    expect(errorTitle("InvalidGeometryError")).toBe("The polygon is not valid");
    expect(errorTitle("OutOfRegionError")).toBe("The polygon is outside San Bernardino County");
    expect(errorTitle("SiteTooLargeError")).toBe("The site is too large");
    expect(errorTitle("ServerUnavailable")).toBe("The analysis service is not available");
  });

  it("has a generic title for anything else", () => {
    expect(errorTitle("SomethingNew")).toBe("Something went wrong");
  });
});
