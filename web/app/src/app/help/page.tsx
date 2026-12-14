import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "How to get a GeoJSON · Site Check",
  description: "How to get a GeoJSON file of your site for Site Check, or draw the site on the map instead.",
};

/** Help for getting the GeoJSON of a site (feedback from an outside tester, task 2.8). */
export default function HelpPage() {
  return (
    <main className="help">
      <p>
        <Link href="/">← Back to Site Check</Link>
      </p>
      <h1>How to get a GeoJSON of your site</h1>
      <p>
        A GeoJSON is a small text file (<code>.geojson</code> or <code>.json</code>) with the outline of a piece of land
        and its coordinates. GIS programs and many online maps can save one.
      </p>

      <h2>No file? Draw the site on the map</h2>
      <p>
        You do not need a file. On the main page, click <strong>Draw on the map</strong>, click each corner of the site
        on the map (at least 3), then click the first corner again, double-click the last one or click{" "}
        <strong>Finish polygon</strong>.
      </p>

      <h2>Make a file online with geojson.io</h2>
      <ol>
        <li>
          Open{" "}
          <a href="https://geojson.io" target="_blank" rel="noreferrer">
            geojson.io
          </a>{" "}
          and find the site on the map (it has a search box).
        </li>
        <li>Draw it with the polygon tool.</li>
        <li>
          Click <strong>Export</strong>, save it as GeoJSON and upload that file here.
        </li>
      </ol>

      <h2>Export it from QGIS</h2>
      <ol>
        <li>
          Right-click the layer with the site and choose <strong>Export → Save Features As…</strong>
        </li>
        <li>
          Choose the format <strong>GeoJSON</strong>. Any coordinate system works: the file says which one it uses.
        </li>
        <li>
          To save only some parcels, select them first and tick <strong>Save only selected features</strong>.
        </li>
      </ol>
      <p>
        County parcels are published by the County of San Bernardino on its{" "}
        <a href="https://open.sbcounty.gov" target="_blank" rel="noreferrer">
          open data portal
        </a>
        .
      </p>

      <h2>What the file must contain</h2>
      <ul>
        <li>A polygon (or multipolygon) inside San Bernardino County, CA.</li>
        <li>
          One site per analysis. If the file has several features, for example several parcels, Site Check asks which
          one to analyze.
        </li>
        <li>A site between 1 m² and 50 km² (about 19 square miles), in a file of up to 5 MB.</li>
      </ul>
    </main>
  );
}
