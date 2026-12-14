import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from site_check_core.errors import InvalidGeometryError, OutOfRegionError
from site_check_core.geometry import parse_geojson
from site_check_core.layers import load_manifest
from site_check_core.overlay import SiteCheckResult, analyze_site
from site_check_core.serialize import RESULT_SCHEMA_VERSION, error_to_dict, result_to_dict
from site_check_core.sources import GeoPackageLayerSource
from site_check_core.tabulate import NO_DATA_CLASS

TEST_POLYGONS = Path(__file__).resolve().parents[2] / "data" / "test_polygons"
# Extensión aproximada del condado de San Bernardino en grados.
COUNTY_LON = (-118.0, -114.0)
COUNTY_LAT = (33.8, 35.9)


def _result(name: str) -> SiteCheckResult:
    registry = load_manifest(TEST_POLYGONS / "fixtures" / "manifest.json")
    site = parse_geojson(json.loads((TEST_POLYGONS / name).read_text(encoding="utf-8")))
    return analyze_site(site, GeoPackageLayerSource(registry), registry)


@pytest.fixture(scope="module")
def border() -> dict[str, Any]:
    return result_to_dict(_result("border_high_very_high.geojson"))


def _layer(data: dict[str, Any], layer_id: str) -> dict[str, Any]:
    return next(layer for layer in data["layers"] if layer["layer_id"] == layer_id)


def _classes(data: dict[str, Any], layer_id: str) -> dict[str, dict[str, Any]]:
    return {item["hazard_class"]: item for item in _layer(data, layer_id)["classes"]}


def _assert_in_county(coordinates: Any) -> None:
    if isinstance(coordinates[0], float):
        lon, lat = coordinates
        assert COUNTY_LON[0] < lon < COUNTY_LON[1]
        assert COUNTY_LAT[0] < lat < COUNTY_LAT[1]
        return
    for part in coordinates:
        _assert_in_county(part)


def test_result_is_plain_json(border: dict[str, Any]) -> None:
    assert json.loads(json.dumps(border)) == border


def test_header_has_version_region_and_area(border: dict[str, Any]) -> None:
    result = _result("border_high_very_high.geojson")

    assert border["schema_version"] == RESULT_SCHEMA_VERSION
    assert border["region"] == result.region_name
    assert border["site_area_m2"] == result.site_area_m2


def test_jurisdictions_name_every_city_of_the_site(border: dict[str, Any]) -> None:
    assert border["jurisdictions"] == [
        {
            "name": "Unincorporated San Bernardino County, CA",
            "area_m2": pytest.approx(160_000, rel=1e-3),
            "pct": 100.0,
        }
    ]
    assert all(layer["layer_id"] != "city_limits" for layer in border["layers"])


def test_jurisdictions_are_empty_without_a_city_layer() -> None:
    result = replace(_result("border_high_very_high.geojson"), city=None)

    assert result_to_dict(result)["jurisdictions"] == []


def test_layers_keep_the_manifest_order(border: dict[str, Any]) -> None:
    ids = [layer["layer_id"] for layer in border["layers"]]

    assert ids == ["fhsz_sra", "fhsz_lra", "nfhl_flood_zones"]


def test_classes_carry_the_exact_core_percentages(border: dict[str, Any]) -> None:
    result = _result("border_high_very_high.geojson")
    sra = next(layer for layer in result.layers if layer.layer.layer_id == "fhsz_sra")

    classes = _classes(border, "fhsz_sra")

    for share in sra.shares:
        assert classes[share.hazard_class]["pct"] == share.pct
        assert classes[share.hazard_class]["area_m2"] == share.area_m2


def test_uncovered_part_is_a_no_data_class_without_geometry(border: dict[str, Any]) -> None:
    no_data = _classes(border, "fhsz_lra")[NO_DATA_CLASS]

    assert no_data["pct"] == pytest.approx(100.0)
    assert no_data["geometry"] is None


def test_class_geometries_are_geojson_in_lon_lat(border: dict[str, Any]) -> None:
    very_high = _classes(border, "fhsz_sra")["Very High"]["geometry"]

    assert very_high["type"] in {"Polygon", "MultiPolygon"}
    _assert_in_county(very_high["coordinates"])


def test_site_geometry_is_geojson_in_lon_lat(border: dict[str, Any]) -> None:
    assert border["site"]["type"] in {"Polygon", "MultiPolygon"}
    _assert_in_county(border["site"]["coordinates"])


def test_layer_carries_source_date_status_and_notes(border: dict[str, Any]) -> None:
    nfhl = _layer(border, "nfhl_flood_zones")

    assert nfhl["publisher"] == "FEMA"
    assert nfhl["status"] == "effective"
    assert "hazards.fema.gov" in nfhl["source_url"]
    assert nfhl["downloaded_at"].startswith("20")
    assert "flood insurance" in nfhl["notes"]


def test_error_names_its_type_and_message() -> None:
    error = OutOfRegionError("San Bernardino County, CA")

    assert error_to_dict(error) == {"error": "OutOfRegionError", "message": str(error)}


def test_invalid_geometry_error_keeps_the_reason() -> None:
    data = error_to_dict(InvalidGeometryError("Self-intersection[1 2]"))

    assert data["error"] == "InvalidGeometryError"
    assert "Self-intersection[1 2]" in data["message"]
