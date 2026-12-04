# Site Check

Draw or upload a polygon (a parcel or a project footprint) and Site Check overlays it on public hazard layers. For each layer it reports the **percentage of the area affected**, along with the source and date of the data.

- **Initial region:** San Bernardino County, California.
- **MVP layers:** CAL FIRE Fire Hazard Severity Zones (FHSZ, State and Local Responsibility Areas) and FEMA flood zones (NFHL, *effective* data only).
- **One core, three interfaces:** a single Python package (`core/site_check_core`) powers QGIS Desktop, QGIS Server and a web app.

> **Status:** Phase 1 (MVP in QGIS), in progress. The overlay engine, the PDF report and the QGIS Processing plugin work; real-parcel validation and the Windows install are pending.

## Getting started

Requires Python 3.12 or newer (QGIS 4 ships with Python 3.12).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
```

## Reference data

The GeoPackages in `data/reference/` are not committed to git. Generate them with:

```bash
python scripts/fetch_reference.py            # or --out-dir <folder>
```

This takes about 15 minutes, most of it for FEMA's NFHL. See [data/README.md](data/README.md) for the sources and the `manifest.json` format.

## QGIS plugin

Requires QGIS 4.0 or newer. Build the installable zip, which bundles a copy of the core:

```bash
python scripts/package_plugin.py             # writes dist/site_check-<version>.zip
```

In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**. Then run **Processing Toolbox → Site Check → Site check (hazard overlay)**. Point *Reference data folder* at the folder with `manifest.json` (or set `SITE_CHECK_REFERENCE_DIR`); the plugin remembers it. The algorithm writes a results table and a zones layer. If you choose a PDF file, it also writes one report with a section per parcel, titled with the *Parcel name field* (for example the APN). Tick *Selected features only* to report on just a few parcels. It uses shapely, pyproj and pyogrio from the Python that ships with QGIS.

## Quality checks

```bash
ruff check . && ruff format --check .
mypy core scripts qgis_plugin   # strict on core/
pytest                    # no network access needed
```

The same checks run on every commit (pre-commit) and in GitHub Actions.

## Repository layout

| Folder | Contents |
|---|---|
| `core/` | `site_check_core`: pure logic, no UI or HTTP |
| `scripts/` | Reference-layer ingestion and test expectations |
| `qgis_plugin/` | Processing provider for QGIS Desktop (Phase 1) |
| `server/` | QGIS Server GEOAPI extension + Docker (Phase 2) |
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

A gap in a hazard layer means **no data**, not **no risk**. For example, federal lands have no FHSZ classification.
