"""The core against the 5 test polygons and their expected result.

It uses the clips in `data/test_polygons/fixtures/` (no network). `expected.json`
was computed with GeoPandas, without the core, and David checked it in QGIS.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from site_check_core import errors
from site_check_core.geometry import parse_geojson
from site_check_core.layers import LayerRegistry, load_manifest
from site_check_core.overlay import SiteCheckResult, analyze_site
from site_check_core.settings import AREA_TOLERANCE_PCT
from site_check_core.sources import GeoPackageLayerSource

TEST_POLYGONS = Path(__file__).resolve().parents[2] / "data" / "test_polygons"
EXPECTED: dict[str, dict[str, Any]] = json.loads(
    (TEST_POLYGONS / "expected.json").read_text(encoding="utf-8")
)
NUMERIC_CASES = sorted(name for name, case in EXPECTED.items() if "layers" in case)
ERROR_CASES = sorted(name for name, case in EXPECTED.items() if "expected_error" in case)


@pytest.fixture(scope="module")
def registry() -> LayerRegistry:
    return load_manifest(TEST_POLYGONS / "fixtures" / "manifest.json")


def _analyze(name: str, registry: LayerRegistry) -> SiteCheckResult:
    site = parse_geojson(json.loads((TEST_POLYGONS / name).read_text(encoding="utf-8")))
    return analyze_site(site, GeoPackageLayerSource(registry), registry)


@pytest.mark.parametrize("name", NUMERIC_CASES)
def test_affected_area_matches_expected(name: str, registry: LayerRegistry) -> None:
    result = _analyze(name, registry)

    for layer in result.layers:
        expected = EXPECTED[name]["layers"][layer.layer.layer_id]
        actual = {share.hazard_class: share.pct for share in layer.shares}
        assert actual.keys() == expected.keys(), layer.layer.layer_id
        for hazard_class, pct in expected.items():
            assert actual[hazard_class] == pytest.approx(pct, abs=AREA_TOLERANCE_PCT)


@pytest.mark.parametrize("name", NUMERIC_CASES)
def test_site_area_matches_expected(name: str, registry: LayerRegistry) -> None:
    expected_area = EXPECTED[name]["area_m2"]

    assert _analyze(name, registry).site_area_m2 == pytest.approx(expected_area, rel=0.001)


@pytest.mark.parametrize("name", ERROR_CASES)
def test_invalid_cases_raise_the_expected_error(name: str, registry: LayerRegistry) -> None:
    error_type = getattr(errors, EXPECTED[name]["expected_error"])

    with pytest.raises(error_type):
        _analyze(name, registry)


def test_every_hazard_layer_is_reported(registry: LayerRegistry) -> None:
    result = _analyze("outside_all_layers.geojson", registry)

    assert [layer.layer.layer_id for layer in result.layers] == [
        "fhsz_sra",
        "fhsz_lra",
        "nfhl_flood_zones",
    ]
    assert all(layer.no_data_pct == pytest.approx(100.0) for layer in result.layers)
