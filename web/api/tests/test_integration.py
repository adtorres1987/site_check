"""Integration: the 5 test polygons against the real API (FastAPI → QGIS Server).

It is skipped without an API. To run it:

    docker compose up -d --build
    SITE_CHECK_API_URL=http://localhost:8090 pytest web/api/tests/test_integration.py

Each polygon is compared with two references: `expected.json` (GeoPandas, without the
core, ±1 %) and the local core on `data/reference/` (what QGIS Desktop gives).
"""

import io
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest
from pypdf import PdfReader

from site_check_core.errors import SiteCheckError
from site_check_core.geometry import parse_geojson
from site_check_core.layers import LayerRegistry, load_manifest
from site_check_core.overlay import analyze_site
from site_check_core.serialize import RESULT_SCHEMA_VERSION, error_to_dict, result_to_dict
from site_check_core.settings import AREA_TOLERANCE_PCT, reference_data_dir
from site_check_core.sources import GeoPackageLayerSource
from site_check_core.tabulate import NO_DATA_CLASS

API_URL = os.environ.get("SITE_CHECK_API_URL", "").rstrip("/")
TEST_POLYGONS = Path(__file__).resolve().parents[3] / "data" / "test_polygons"
EXPECTED: dict[str, dict[str, Any]] = json.loads(
    (TEST_POLYGONS / "expected.json").read_text(encoding="utf-8")
)
NUMERIC_CASES = sorted(name for name, case in EXPECTED.items() if "layers" in case)
ERROR_CASES = sorted(name for name, case in EXPECTED.items() if "expected_error" in case)
EXPECTED_AREA_REL_TOLERANCE = 0.001
CORE_PCT_TOLERANCE = 1e-6
"""Margin for rounding between PROJ/GEOS versions against the local core."""
MAX_RESPONSE_S = 5.0
"""Phase 2 gate: an answer in under 5 s for a typical site."""
TIMEOUT_S = 60
SAN_FRANCISCO = {
    "type": "Polygon",
    "coordinates": [
        [[-122.42, 37.77], [-122.41, 37.77], [-122.41, 37.78], [-122.42, 37.78], [-122.42, 37.77]]
    ],
}

LARGE_SITE = {
    "type": "Polygon",
    "coordinates": [
        [[-117.3, 34.2], [-117.2, 34.2], [-117.2, 34.3], [-117.3, 34.3], [-117.3, 34.2]]
    ],
}
"""About 102 km² in the San Bernardino Mountains: more than the 50 km² maximum."""

pytestmark = pytest.mark.skipif(not API_URL, reason="SITE_CHECK_API_URL is not set")


@pytest.fixture(scope="module")
def registry() -> LayerRegistry:
    return load_manifest(reference_data_dir() / "manifest.json")


def _post(path: str, body: bytes) -> tuple[int, str, bytes]:
    request = urllib.request.Request(
        f"{API_URL}{path}",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            return response.status, response.headers.get_content_type(), response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get_content_type(), error.read()


def _analyze(name: str) -> tuple[int, dict[str, Any]]:
    status, content_type, payload = _post("/api/analyze", (TEST_POLYGONS / name).read_bytes())
    assert content_type == "application/json"
    return status, json.loads(payload)


def _shares(layer: dict[str, Any]) -> dict[str, float]:
    return {
        item["hazard_class"]: item["pct"]
        for item in layer["classes"]
        if item["hazard_class"] != NO_DATA_CLASS
    }


def _local(name: str, registry: LayerRegistry) -> dict[str, Any]:
    try:
        site = parse_geojson(json.loads((TEST_POLYGONS / name).read_bytes()))
        return result_to_dict(analyze_site(site, GeoPackageLayerSource(registry), registry))
    except SiteCheckError as error:
        return error_to_dict(error)


@pytest.mark.parametrize("name", NUMERIC_CASES)
def test_api_matches_the_independent_reference(name: str) -> None:
    status, result = _analyze(name)

    assert status == 200
    assert result["schema_version"] == RESULT_SCHEMA_VERSION
    assert result["site_area_m2"] == pytest.approx(
        EXPECTED[name]["area_m2"], rel=EXPECTED_AREA_REL_TOLERANCE
    )
    expected_layers = EXPECTED[name]["layers"]
    assert [layer["layer_id"] for layer in result["layers"]] == list(expected_layers)
    for layer in result["layers"]:
        expected = expected_layers[layer["layer_id"]]
        actual = _shares(layer)
        assert actual.keys() == expected.keys(), layer["layer_id"]
        for hazard_class, pct in expected.items():
            assert actual[hazard_class] == pytest.approx(pct, abs=AREA_TOLERANCE_PCT)


@pytest.mark.parametrize("name", NUMERIC_CASES)
def test_api_matches_the_local_core(name: str, registry: LayerRegistry) -> None:
    _, result = _analyze(name)
    local = _local(name, registry)

    assert result["region"] == local["region"]
    for api_layer, local_layer in zip(result["layers"], local["layers"], strict=True):
        api_shares, local_shares = _shares(api_layer), _shares(local_layer)
        assert api_shares.keys() == local_shares.keys()
        for hazard_class, pct in local_shares.items():
            assert api_shares[hazard_class] == pytest.approx(pct, abs=CORE_PCT_TOLERANCE)


@pytest.mark.parametrize("name", ERROR_CASES)
def test_invalid_polygon_is_the_same_error_as_the_core(name: str, registry: LayerRegistry) -> None:
    status, result = _analyze(name)

    assert status == 400
    assert result["error"] == EXPECTED[name]["expected_error"]
    assert result == _local(name, registry)


def test_site_outside_the_county_is_a_clear_error() -> None:
    status, content_type, payload = _post("/api/analyze", json.dumps(SAN_FRANCISCO).encode())

    assert status == 422
    assert content_type == "application/json"
    error = json.loads(payload)
    assert error["error"] == "OutOfRegionError"
    assert error["message"]


def test_site_over_the_area_limit_is_a_clear_error() -> None:
    status, content_type, payload = _post("/api/analyze", json.dumps(LARGE_SITE).encode())

    assert status == 422
    assert content_type == "application/json"
    error = json.loads(payload)
    assert error["error"] == "SiteTooLargeError"
    assert "50 km² maximum" in error["message"]


@pytest.mark.parametrize("name", NUMERIC_CASES)
def test_analysis_answers_in_under_five_seconds(name: str) -> None:
    started = time.perf_counter()
    status, _ = _analyze(name)

    assert status == 200
    assert time.perf_counter() - started < MAX_RESPONSE_S


def test_report_is_a_pdf_named_after_the_site() -> None:
    body = (TEST_POLYGONS / "inside_very_high.geojson").read_bytes()

    status, content_type, payload = _post("/api/report?name=APN%200001", body)

    assert status == 200
    assert content_type == "application/pdf"
    assert "APN 0001" in PdfReader(io.BytesIO(payload)).pages[0].extract_text()
