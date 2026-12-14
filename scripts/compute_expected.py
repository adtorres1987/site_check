"""Compute the expected result of the test polygons.

Usage:
    python scripts/compute_expected.py

Reads each case in `TEST_CASES`, overlays its polygon on the layers in
`data/reference/` and writes `data/test_polygons/expected.json`.

This computation is **independent** of `site_check_core` (it uses GeoPandas
directly): it is the reference for validating the core in Phase 1. The
values must be checked by hand in QGIS before closing Phase 0.
"""

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import geopandas as gpd
from shapely import union_all
from shapely.geometry.base import BaseGeometry

from reference_sources import HAZARD_SOURCES
from site_check_core.settings import AREA_CRS, reference_data_dir

logger = logging.getLogger("compute_expected")

TEST_POLYGONS_DIR = Path(__file__).resolve().parents[1] / "data" / "test_polygons"
EXPECTED_FILE_NAME = "expected.json"
PCT_DECIMALS = 2
FULL_PCT = 100.0
AREA_TOLERANCE_PCT = 1.0

CLASS_FIELDS: dict[str, str] = {source.layer_id: source.class_field for source in HAZARD_SOURCES}
"""Field that holds the class of each hazard layer."""


@dataclass(frozen=True)
class TestCase:
    """A test polygon and what is expected of it."""

    file_name: str
    description: str
    expected_error: str | None = None


TEST_CASES: tuple[TestCase, ...] = (
    TestCase("inside_very_high.geojson", "Fully inside an SRA Very High zone."),
    TestCase("outside_all_layers.geojson", "Outside every hazard layer."),
    TestCase("border_high_very_high.geojson", "Crosses the High / Very High border (about 50/50)."),
    TestCase(
        "inside_very_high_epsg2229.geojson",
        "Same polygon as inside_very_high, in EPSG:2229 (State Plane Zone V, US feet).",
    ),
    TestCase(
        "invalid_self_intersection.geojson",
        "Self-intersecting bowtie: must raise a controlled error.",
        expected_error="InvalidGeometryError",
    ),
)


def area_pct_by_class(
    polygon: BaseGeometry, layer: gpd.GeoDataFrame, class_field: str
) -> dict[str, float]:
    """Percentage of the polygon covered by each class of the layer.

    Features of the same class are merged before measuring, so overlapping
    zones are not counted twice.

    Args:
        polygon: Polygon in the same (metric) CRS as the layer.
        layer: Hazard layer.
        class_field: Field with the class (e.g. `FLD_ZONE`).

    Returns:
        Class → % of the polygon area, rounded; only classes with area > 0.
    """
    candidates = layer[layer.intersects(polygon)]
    result: dict[str, float] = {}
    for zone, group in candidates.groupby(class_field):
        covered = union_all(group.geometry.intersection(polygon).to_numpy()).area
        if covered > 0:
            result[str(zone)] = round(FULL_PCT * covered / polygon.area, PCT_DECIMALS)
    return result


def load_polygon(path: Path) -> BaseGeometry:
    """Read a single-polygon GeoJSON and return it in `AREA_CRS`."""
    frame = gpd.read_file(path).to_crs(AREA_CRS)
    geometry: BaseGeometry = frame.geometry.iloc[0]
    return geometry


def expected_for_case(case: TestCase, layers: dict[str, gpd.GeoDataFrame]) -> dict[str, Any]:
    """Build the `expected.json` entry for a case."""
    entry: dict[str, Any] = {"description": case.description}
    if case.expected_error:
        entry["expected_error"] = case.expected_error
        return entry
    polygon = load_polygon(TEST_POLYGONS_DIR / case.file_name)
    entry["area_m2"] = round(polygon.area, PCT_DECIMALS)
    entry["tolerance_pct"] = AREA_TOLERANCE_PCT
    entry["layers"] = {
        layer_id: area_pct_by_class(polygon, layer, CLASS_FIELDS[layer_id])
        for layer_id, layer in layers.items()
    }
    return entry


def load_layers(reference_dir: Path) -> dict[str, gpd.GeoDataFrame]:
    """Load the hazard layers of `reference_dir` in `AREA_CRS`."""
    return {
        layer_id: gpd.read_file(reference_dir / f"{layer_id}.gpkg").to_crs(AREA_CRS)
        for layer_id in CLASS_FIELDS
    }


def main() -> None:
    """Compute every case and write `expected.json`."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    layers = load_layers(reference_data_dir())
    expected = {case.file_name: expected_for_case(case, layers) for case in TEST_CASES}
    path = TEST_POLYGONS_DIR / EXPECTED_FILE_NAME
    path.write_text(json.dumps(expected, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    logger.info("Expected results written to %s", path)


if __name__ == "__main__":
    main()
