# Site Check

Draw or upload a polygon (a parcel or a project footprint) and Site Check overlays it on public hazard layers. For each layer it reports the **percentage of the area affected**, along with the source and date of the data.

- **Initial region:** San Bernardino County, California.
- **MVP layers:** CAL FIRE Fire Hazard Severity Zones (FHSZ, State and Local Responsibility Areas) and FEMA flood zones (NFHL, *effective* data only).
- **One core, three interfaces:** a single Python package (`core/site_check_core`) powers QGIS Desktop, QGIS Server and a web app.

> **Status:** Phase 1 (MVP in QGIS) is complete: the QGIS plugin runs on Mac and Windows and matched the official CAL FIRE and FEMA viewers on real parcels. Phase 2 (server + web) is in progress: the QGIS Server service works.

## Getting started

Requires Python 3.12 or newer (QGIS 4 ships with Python 3.12).

Dependencies are pinned in `uv.lock`. `uv` itself is a dev dependency, so it is installed with pip once and then kept by the lock:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install uv
uv sync --extra dev      # installs exactly what uv.lock says
pre-commit install
```

After changing dependencies in `pyproject.toml`, run `uv lock` and commit `uv.lock`. The API image installs from the lock, and the QGIS Server image is pinned by digest in `server/Dockerfile`.

## Reference data

The GeoPackages in `data/reference/` are not committed to git. Generate them with:

```bash
python scripts/fetch_reference.py                      # or --out-dir <folder>
python scripts/fetch_reference.py --only city_limits   # just one layer, into an existing manifest.json
```

The full download takes about 15 minutes, most of it for FEMA's NFHL. See [data/README.md](data/README.md) for the sources and the `manifest.json` format.

## QGIS plugin

Requires QGIS 4.0 or newer. Build the installable zip, which bundles a copy of the core:

```bash
python scripts/package_plugin.py             # writes dist/site_check-<version>.zip
```

In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**. Then run **Processing Toolbox → Site Check → Site check (hazard overlay)**. Point *Reference data folder* at the folder with `manifest.json` and its `.gpkg` files (or set `SITE_CHECK_REFERENCE_DIR`); the plugin remembers it. On another computer, copy the whole `data/reference/` folder: it is not in git. The algorithm writes a results table and a zones layer. If you choose a PDF file, it also writes one report with a section per parcel, titled with the *Parcel name field* (for example the APN). Tick *Selected features only* to report on just a few parcels. It uses shapely, pyproj and pyogrio from the Python that ships with QGIS.

## QGIS Server

`server/` adds a `SITECHECK` service to QGIS Server 4.4. The client sends only the polygon; the reference layers live on the server.

```bash
docker compose up -d --build                   # builds the image, mounts data/reference read-only

curl -X POST -H "Content-Type: application/json" \
    --data-binary @data/test_polygons/inside_very_high.geojson \
    "http://localhost:8089/ows/?SERVICE=SITECHECK&REQUEST=Analyze"           # JSON
# REQUEST=Report&NAME=<title> returns the PDF instead
```

Errors come back as JSON (`{"error": ..., "message": ...}`): 400 for an invalid polygon or request, 422 for a polygon outside the county or outside the allowed site area (from 1 m² to 50 km², about 12,350 acres; set `SITE_CHECK_MIN_SITE_AREA_M2` or `SITE_CHECK_MAX_SITE_AREA_KM2` to change them), 503 if the reference data is missing, 500 (`InternalError`, details only in the log) for anything unexpected. The container is healthy once it can analyze a test polygon, so missing data shows up as unhealthy; after 3 failed checks in a row (about 90 s) the health check restarts QGIS Server. Bodies are limited to 5 MiB (413). Set `SITE_CHECK_SERVER_PORT` to use a port other than 8089. The official image is amd64 only; on Apple Silicon Docker runs it under emulation. To check the server against the core: `SITE_CHECK_SERVER_URL=http://localhost:8089/ows/ pytest server/tests/test_service_http.py`.

## Web API

`web/api/` is a FastAPI app and the single entry point for clients. It checks that the body is a valid polygon (with the same core functions the server uses), then passes it to the `SITECHECK` service and returns the server's answer unchanged, so the web shows the same numbers as QGIS Server. `docker compose up` starts it next to the server.

```bash
curl -X POST --data-binary @data/test_polygons/inside_very_high.geojson \
    http://localhost:8090/api/analyze                                       # JSON
curl -X POST --data-binary @data/test_polygons/inside_very_high.geojson \
    -o report.pdf "http://localhost:8090/api/report?name=APN%20029829534"   # PDF
curl "http://localhost:8090/api/geocode?address=385+N+Arrowhead+Ave,+San+Bernardino,+CA"   # address search
```

`GET /api/geocode` passes the address to the U.S. Census Geocoder (free, no key; it has no CORS, so the browser cannot call it directly) and returns up to 5 matches as `{"matches": [{"address", "lon", "lat"}]}`. It understands street addresses, not place names. The address is not stored: the API's logs keep the path of each request without its query string. Errors: 400 empty address, 502 unexpected geocoder reply, 503 geocoder not responding.

Errors use the same JSON as the server: 400 invalid polygon or request (rejected before reaching the server), 413 over 5 MiB, 422 outside the county, under 1 m² or over 50 km², 500 unexpected error, 502 unexpected server reply, 503 server not responding. Every error, 500 included, carries the CORS headers, so the browser can show it. Settings: `SITE_CHECK_QGIS_SERVER_URL` (default `http://localhost:8089/ows/`), `SITE_CHECK_ALLOWED_ORIGINS` (CORS, comma-separated, default `http://localhost:3000`), `SITE_CHECK_GEOCODER_URL` (default: the Census `locations/onelineaddress` endpoint) and `SITE_CHECK_API_PORT` (default 8090). To run it outside Docker: `uvicorn site_check_api.app:app --app-dir web/api --reload`.

Integration tests send the 5 test polygons through the running API and compare each answer with `expected.json` and with the core run locally on `data/reference/`; they also check the out-of-county error, the 5 s limit and the PDF. They need the stack up and are skipped otherwise. CI runs them on every push and pull request with the clipped layers in `data/test_polygons/fixtures/` (`SITE_CHECK_DATA_DIR` chooses the folder compose mounts):

```bash
SITE_CHECK_API_URL=http://localhost:8090 pytest web/api/tests/test_integration.py
```

## Web app

`web/app/` is a Next.js page with a MapLibre map. Search an address to find the site, then draw it by clicking on the map, or upload a GeoJSON file (any CRS it declares; EPSG:4326 if none; with several features, you choose one). A help page (`/help`) explains how to get a GeoJSON. Then analyze it, see the site's city and each layer's zones on the map (in the same colors as the PDF), and download the PDF report. It talks only to the web API.

```bash
docker compose up -d --build        # QGIS Server + API on localhost:8090
cd web/app && npm install && npm run dev   # http://localhost:3000
```

Settings: `NEXT_PUBLIC_SITE_CHECK_API_URL` (default `http://localhost:8090`) and `NEXT_PUBLIC_MAP_STYLE_URL` (default: OpenFreeMap's Positron basemap, no key needed). The API only accepts browser calls from the origins in `SITE_CHECK_ALLOWED_ORIGINS`.

## Quality checks

```bash
ruff check . && ruff format --check .
mypy core scripts qgis_plugin server web/api   # strict on core/ and the API
pytest                    # no network access needed
cd web/app && npm run lint && npm run typecheck && npm test
```

The same checks run on every commit (pre-commit) and in GitHub Actions.

## Repository layout

| Folder | Contents |
|---|---|
| `core/` | `site_check_core`: pure logic, no UI or HTTP |
| `scripts/` | Reference-layer ingestion and test expectations |
| `qgis_plugin/` | Processing provider for QGIS Desktop (Phase 1) |
| `server/` | QGIS Server plugin with the `SITECHECK` service + Docker (Phase 2) |
| `web/` | FastAPI (`api/`) + Next.js with MapLibre (`app/`) (Phase 2) |
| `data/test_polygons/` | Test polygons with their expected results |
| `docs/linkedin/` | One post per completed phase |

## Data sources

| Layer | Publisher | Status |
|---|---|---|
| Fire Hazard Severity Zones, SRA | CAL FIRE / OSFM | Adopted; in effect since April 1, 2024 |
| Fire Hazard Severity Zones, LRA | CAL FIRE / OSFM | **Recommended** map (March 24, 2025); each city adopts it by ordinance |
| Flood Hazard Zones (NFHL) | FEMA | Effective data only |
| County boundary | U.S. Census Bureau (TIGERweb) | Current |
| City boundaries (names the site's city) | CDTFA | Current; tax-jurisdiction boundaries, not precise legal city limits |

A gap in a hazard layer means **no data**, not **no risk**. For example, federal lands have no FHSZ classification.
