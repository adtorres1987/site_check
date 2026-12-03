# Test polygons

Five cases, each with its expected result in `expected.json`. The percentages are computed by `python scripts/compute_expected.py` with GeoPandas, **without using `site_check_core`**, so they can serve as an independent check of the core in Phase 1. Areas are measured in EPSG:3310 against the layers in `data/reference/` (see `data/reference/manifest.json` for the download date).

Every square is 400 × 400 m (16 ha) in EPSG:3310.

| File | Approx. location (lon, lat) | How it was chosen | Expected result |
|---|---|---|---|
| `inside_very_high.geojson` | -117.2058, 34.2564 (San Bernardino Mountains) | Center of the largest inscribed circle (r ≈ 1,787 m) of the largest SRA Very High polygon | SRA Very High 100%; NFHL D 72.47% + X 27.53% |
| `outside_all_layers.geojson` | -115.7087, 35.7986 (northern county edge) | Largest area of the county with no FHSZ and no NFHL (8.8 km², r ≈ 898 m) | No layer |
| `border_high_very_high.geojson` | -117.3922, 34.3796 | Point on the shared SRA High / Very High border; the square is 100% covered by the two zones | SRA High 50% + Very High 50%; NFHL D 100% |
| `inside_very_high_epsg2229.geojson` | Same as `inside_very_high` | The same square, stored in EPSG:2229 (State Plane Zone V, US feet) | Same as `inside_very_high` |
| `invalid_self_intersection.geojson` | Same as `inside_very_high` | Self-intersecting bowtie | `InvalidGeometryError` |

## Notes

- **NFHL covers almost the whole county** (52,051 of 52,073 km²). Most of the desert is zone D (undetermined risk), so a "no flood" polygon almost never falls outside NFHL; it lands in zone X or D instead.
- **The `outside_all_layers` area has no data; that does not mean it has no risk.** The report must say "no data" in such cases, not "0% risk".
- **The `border_high_very_high` square splits exactly 50/50** because the High / Very High border is a straight north–south line through its center (confirmed visually in QGIS).

## Manual review in QGIS (Phase 0 gate)

For each case with a numeric result:

1. Open the GeoJSON and the `data/reference/` layers in a project set to EPSG:3310.
2. Run *Vector → Geoprocessing Tools → Intersection* (polygon × layer).
3. Compute `$area` in the result's attribute table and sum it by class (`FHSZ_Description` or `FLD_ZONE`).
4. Compare with `expected.json`. The difference must be ≤ `tolerance_pct` (1%).
5. Open `invalid_self_intersection.geojson` and confirm with *Check Validity* that it is invalid.

Record the outcome in the project's progress log.

## Fixtures for automated tests

`fixtures/` holds small excerpts of the real reference layers: each hazard layer is clipped to a 1 km margin around every test polygon, and the county boundary is copied whole. Its `manifest.json` keeps the original source and download date. The core tests (`core/tests/test_reference_polygons.py`) run against these excerpts, so CI needs neither network access nor the full GeoPackages, and gets the same results as the full data.

Regenerate them after re-downloading the reference data:

```bash
python scripts/build_fixtures.py
```
