"""El servicio SITECHECK en un QGIS Server real, contra el núcleo local.

Se salta si no hay servidor. Para correrlo:

    docker compose up -d --build
    SITE_CHECK_SERVER_URL=http://localhost:8089/ows/ pytest server/tests/test_service_http.py

Compara con el núcleo sobre los datos completos de `data/reference/`.
"""

import io
import json
import os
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
from site_check_core.serialize import error_to_dict, result_to_dict
from site_check_core.settings import reference_data_dir
from site_check_core.sources import GeoPackageLayerSource
from site_check_server.handler import MAX_BODY_BYTES

SERVER_URL = os.environ.get("SITE_CHECK_SERVER_URL", "")
TEST_POLYGONS = Path(__file__).resolve().parents[2] / "data" / "test_polygons"
POLYGONS = sorted(path.name for path in TEST_POLYGONS.glob("*.geojson"))
PCT_TOLERANCE = 1e-6
"""Margen por redondeo entre versiones de PROJ/GEOS (lo medido es ~1e-10 puntos)."""
AREA_REL_TOLERANCE = 1e-9
TIMEOUT_S = 60

pytestmark = pytest.mark.skipif(not SERVER_URL, reason="SITE_CHECK_SERVER_URL is not set")


@pytest.fixture(scope="module")
def registry() -> LayerRegistry:
    return load_manifest(reference_data_dir() / "manifest.json")


def _post(query: str, body: bytes) -> tuple[int, str, bytes]:
    request = urllib.request.Request(
        f"{SERVER_URL}?SERVICE=SITECHECK&{query}",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            return response.status, response.headers.get_content_type(), response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get_content_type(), error.read()


def _local(body: bytes, registry: LayerRegistry) -> dict[str, Any]:
    try:
        site = parse_geojson(json.loads(body))
        return result_to_dict(analyze_site(site, GeoPackageLayerSource(registry), registry))
    except SiteCheckError as error:
        return error_to_dict(error)


def _assert_same_result(server: dict[str, Any], local: dict[str, Any]) -> None:
    assert server["region"] == local["region"]
    assert server["site_area_m2"] == pytest.approx(local["site_area_m2"], rel=AREA_REL_TOLERANCE)
    for server_layer, local_layer in zip(server["layers"], local["layers"], strict=True):
        assert server_layer["layer_id"] == local_layer["layer_id"]
        server_classes = {item["hazard_class"]: item["pct"] for item in server_layer["classes"]}
        local_classes = {item["hazard_class"]: item["pct"] for item in local_layer["classes"]}
        assert server_classes.keys() == local_classes.keys()
        for name, pct in local_classes.items():
            assert server_classes[name] == pytest.approx(pct, abs=PCT_TOLERANCE)


@pytest.mark.parametrize("name", POLYGONS)
def test_server_gives_the_same_result_as_the_core(name: str, registry: LayerRegistry) -> None:
    body = (TEST_POLYGONS / name).read_bytes()

    status, content_type, payload = _post("REQUEST=Analyze", body)

    server, local = json.loads(payload), _local(body, registry)
    assert content_type == "application/json"
    if "error" in local:
        assert status == 400
        assert server == local
    else:
        assert status == 200
        _assert_same_result(server, local)


def test_report_returns_a_pdf_titled_with_the_name() -> None:
    body = (TEST_POLYGONS / "inside_very_high.geojson").read_bytes()

    status, content_type, payload = _post("REQUEST=Report&NAME=APN%200001", body)

    assert status == 200
    assert content_type == "application/pdf"
    assert "APN 0001" in PdfReader(io.BytesIO(payload)).pages[0].extract_text()


def test_unknown_request_is_a_json_error() -> None:
    body = (TEST_POLYGONS / "inside_very_high.geojson").read_bytes()

    status, _, payload = _post("REQUEST=GetMap", body)

    assert status == 400
    assert json.loads(payload)["error"] == "UnknownRequest"


def test_body_over_the_limit_is_a_json_error() -> None:
    status, content_type, payload = _post("REQUEST=Analyze", b" " * (MAX_BODY_BYTES + 1))

    assert status == 413
    assert content_type == "application/json"
    assert json.loads(payload)["error"] == "RequestTooLarge"


def test_body_that_is_not_json_is_a_json_error() -> None:
    status, _, payload = _post("REQUEST=Analyze", b"not json")

    assert status == 400
    assert json.loads(payload)["error"] == "InvalidRequest"
