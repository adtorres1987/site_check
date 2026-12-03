# Site Check

Draw or upload a polygon (a parcel or a project footprint) and Site Check overlays it on public hazard layers. For each layer it reports the **percentage of the area affected**, along with the source and date of the data.

- **Initial region:** San Bernardino County, California.
- **MVP layers:** CAL FIRE Fire Hazard Severity Zones (FHSZ, State and Local Responsibility Areas) and FEMA flood zones (NFHL, *effective* data only).
- **One core, three interfaces:** a single Python package (`core/site_check_core`) powers QGIS Desktop, QGIS Server and a web app.

> **Status:** Phase 0 (foundation). The repository, tooling, reference-data pipeline and test polygons are in place. The overlay engine and the QGIS plugin come in Phase 1. The phased plan lives in [PLAN.md](PLAN.md) (in Spanish).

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

## Quality checks

```bash
ruff check . && ruff format --check .
mypy core scripts         # strict on core/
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
