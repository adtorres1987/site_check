import io
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pypdf import PdfReader

from site_check_core.errors import LayerUnavailableError
from site_check_core.serialize import RESULT_SCHEMA_VERSION
from site_check_core.settings import MAX_BODY_BYTES, MAX_SITE_AREA_ENV, MIN_SITE_AREA_ENV
from site_check_server.handler import (
    JSON_CONTENT_TYPE,
    PDF_CONTENT_TYPE,
    ReferenceData,
    ServiceResponse,
    SiteCheckRequest,
    handle_request,
    load_reference_data,
    unavailable_response,
)

TEST_POLYGONS = Path(__file__).resolve().parents[2] / "data" / "test_polygons"
GENERATED_AT = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
OUTSIDE_COUNTY = {
    "type": "Polygon",
    "coordinates": [[[-122.0, 37.0], [-121.99, 37.0], [-121.99, 37.01], [-122.0, 37.0]]],
}


@pytest.fixture(scope="module")
def data() -> ReferenceData:
    return load_reference_data(TEST_POLYGONS / "fixtures")


def _polygon(name: str) -> bytes:
    return (TEST_POLYGONS / name).read_bytes()


def _call(data: ReferenceData, name: str, body: bytes, site_name: str = "") -> ServiceResponse:
    return handle_request(SiteCheckRequest(name, body, site_name), data, GENERATED_AT)


def _json(response: ServiceResponse) -> dict[str, Any]:
    assert response.content_type == JSON_CONTENT_TYPE
    payload: dict[str, Any] = json.loads(response.body)
    return payload


def test_analyze_returns_the_core_result_as_json(data: ReferenceData) -> None:
    response = _call(data, "Analyze", _polygon("border_high_very_high.geojson"))

    payload = _json(response)
    sra = next(layer for layer in payload["layers"] if layer["layer_id"] == "fhsz_sra")
    pcts = {item["hazard_class"]: item["pct"] for item in sra["classes"]}
    assert response.status == 200
    assert payload["schema_version"] == RESULT_SCHEMA_VERSION
    assert pcts["High"] == pytest.approx(50.0, abs=1.0)
    assert pcts["Very High"] == pytest.approx(50.0, abs=1.0)


def test_request_name_ignores_case(data: ReferenceData) -> None:
    response = _call(data, "ANALYZE", _polygon("inside_very_high.geojson"))

    assert response.status == 200


def test_report_returns_a_pdf_named_after_the_site(data: ReferenceData) -> None:
    response = _call(data, "Report", _polygon("inside_very_high.geojson"), "APN 0001")

    text = PdfReader(io.BytesIO(response.body)).pages[0].extract_text()
    assert response.status == 200
    assert response.content_type == PDF_CONTENT_TYPE
    assert "APN 0001" in text
    assert "2026-12-07 12:00 UTC" in text


def test_report_without_name_uses_a_default_title(data: ReferenceData) -> None:
    response = _call(data, "Report", _polygon("inside_very_high.geojson"))

    text = PdfReader(io.BytesIO(response.body)).pages[0].extract_text()
    assert "Site" in text


def test_self_intersection_is_a_bad_request(data: ReferenceData) -> None:
    response = _call(data, "Analyze", _polygon("invalid_self_intersection.geojson"))

    payload = _json(response)
    assert response.status == 400
    assert payload["error"] == "InvalidGeometryError"
    assert "Self-intersection" in payload["message"]


def test_polygon_outside_the_county_is_unprocessable(data: ReferenceData) -> None:
    response = _call(data, "Analyze", json.dumps(OUTSIDE_COUNTY).encode())

    payload = _json(response)
    assert response.status == 422
    assert payload["error"] == "OutOfRegionError"


def test_body_that_is_not_json_is_a_bad_request(data: ReferenceData) -> None:
    response = _call(data, "Analyze", b"not json")

    assert response.status == 400
    assert _json(response)["error"] == "InvalidRequest"


def test_json_that_is_not_an_object_is_a_bad_request(data: ReferenceData) -> None:
    response = _call(data, "Analyze", b"[1, 2]")

    assert response.status == 400
    assert _json(response)["error"] == "InvalidRequest"


def test_unknown_request_lists_the_valid_ones(data: ReferenceData) -> None:
    response = _call(data, "GetMap", _polygon("inside_very_high.geojson"))

    payload = _json(response)
    assert response.status == 400
    assert payload["error"] == "UnknownRequest"
    assert "Analyze" in payload["message"]
    assert "Report" in payload["message"]


def test_body_too_large_is_rejected(data: ReferenceData) -> None:
    response = _call(data, "Analyze", b" " * (MAX_BODY_BYTES + 1))

    assert response.status == 413
    assert _json(response)["error"] == "RequestTooLarge"


def test_missing_reference_layer_is_service_unavailable(tmp_path: Path) -> None:
    manifest = json.loads((TEST_POLYGONS / "fixtures" / "manifest.json").read_text())
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    broken = load_reference_data(tmp_path)

    response = _call(broken, "Analyze", _polygon("inside_very_high.geojson"))

    assert response.status == 503
    assert _json(response)["error"] == "LayerUnavailableError"


def test_missing_manifest_is_service_unavailable(tmp_path: Path) -> None:
    with pytest.raises(LayerUnavailableError) as raised:
        load_reference_data(tmp_path)

    response = unavailable_response(raised.value)

    assert response.status == 503
    assert _json(response)["error"] == "LayerUnavailableError"


class _BrokenSource:
    """Fuente que falla con un error que el núcleo no espera."""

    def region_boundary(self) -> Any:
        raise RuntimeError("disk on fire")

    def zones_intersecting(self, layer: Any, area: Any) -> list[Any]:
        raise RuntimeError("disk on fire")


def test_unexpected_error_is_a_json_500_and_is_logged(
    data: ReferenceData, caplog: pytest.LogCaptureFixture
) -> None:
    """Regresión: una excepción sin capturar dejaba QGIS Server colgado."""
    broken = ReferenceData(registry=data.registry, source=_BrokenSource())

    response = _call(broken, "Analyze", _polygon("inside_very_high.geojson"))

    assert response.status == 500
    assert _json(response) == {
        "error": "InternalError",
        "message": "The analysis failed unexpectedly. Please try again later.",
    }
    assert "disk on fire" in caplog.text


def test_site_over_the_area_limit_is_422(
    data: ReferenceData, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(MAX_SITE_AREA_ENV, "0.1")  # el polígono de prueba mide 0.16 km²

    response = _call(data, "Analyze", _polygon("inside_very_high.geojson"))

    assert response.status == 422
    assert _json(response) == {
        "error": "SiteTooLargeError",
        "message": "The site is 0.2 km², larger than the 0.1 km² maximum",
    }


def test_site_under_the_minimum_area_is_422(
    data: ReferenceData, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(MIN_SITE_AREA_ENV, "200000")  # el polígono de prueba mide 160,004 m²

    response = _call(data, "Analyze", _polygon("inside_very_high.geojson"))

    assert response.status == 422
    assert _json(response) == {
        "error": "SiteTooSmallError",
        "message": "The site is 160,004 m², smaller than the 200,000 m² minimum",
    }
