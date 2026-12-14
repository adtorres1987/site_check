"""Build the test fixtures: small clips of the real layers.

Usage:
    python scripts/build_fixtures.py

Clips each hazard layer in `data/reference/` to a margin around each
test polygon and saves it in `data/test_polygons/fixtures/`, along with a
`manifest.json` that keeps the original source and date. The region
boundary is copied whole. That way the core tests run in CI without network and
without the full GeoPackages, and give the same result as with the real data.
"""

import json
import logging
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

from compute_expected import TEST_POLYGONS_DIR
from fetch_reference import MANIFEST_FILE_NAME, clip_to_boundary
from site_check_core.layers import REGION_LAYER_ID
from site_check_core.settings import AREA_CRS, reference_data_dir

logger = logging.getLogger("build_fixtures")

FIXTURES_DIR = TEST_POLYGONS_DIR / "fixtures"
FIXTURE_MARGIN_M = 1_000.0
"""Margin around each test polygon; it only needs to cover it whole."""


def fixture_mask(polygon_paths: list[Path], margin_m: float) -> gpd.GeoDataFrame:
    """Merge the bounding box of each polygon, grown by `margin_m` meters."""
    boxes = [
        gpd.read_file(path).to_crs(AREA_CRS).envelope.buffer(margin_m, join_style="mitre")
        for path in polygon_paths
    ]
    mask = gpd.GeoSeries(pd.concat(boxes), crs=AREA_CRS).union_all()
    return gpd.GeoDataFrame(geometry=[mask], crs=AREA_CRS)


def build_layer(entry: dict[str, Any], source_dir: Path, mask: gpd.GeoDataFrame) -> int:
    """Copy (boundary) or clip (hazard) a layer into `FIXTURES_DIR`; return its feature count."""
    layer = gpd.read_file(source_dir / entry["file"], layer=entry["layer_name"])
    if entry["layer_name"] != REGION_LAYER_ID:
        layer = clip_to_boundary(layer, mask, target_crs=AREA_CRS)
    layer.to_file(FIXTURES_DIR / entry["file"], layer=entry["layer_name"], driver="GPKG")
    return len(layer)


def main() -> None:
    """Build the fixtures and their manifest."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    source_dir = reference_data_dir()
    manifest = json.loads((source_dir / MANIFEST_FILE_NAME).read_text(encoding="utf-8"))
    mask = fixture_mask(sorted(TEST_POLYGONS_DIR.glob("*.geojson")), FIXTURE_MARGIN_M)
    FIXTURES_DIR.mkdir(exist_ok=True)
    for layer_id, entry in manifest["layers"].items():
        entry["feature_count"] = build_layer(entry, source_dir, mask)
        logger.info("%s: %d features", layer_id, entry["feature_count"])
    path = FIXTURES_DIR / MANIFEST_FILE_NAME
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    logger.info("Fixtures written to %s", FIXTURES_DIR)


if __name__ == "__main__":
    main()
