import json
from pathlib import Path
from typing import Any

import pytest
from shapely.geometry import GeometryCollection, LineString, MultiPolygon, Polygon, box

from site_check_core.errors import InvalidGeometryError
from site_check_core.geometry import (
    SiteInput,
    keep_polygonal,
    parse_geojson,
    prepare_site_geometry,
)
from site_check_core.settings import AREA_CRS, WEB_CRS

TEST_POLYGONS = Path(__file__).resolve().parents[2] / "data" / "test_polygons"


def _load(name: str) -> SiteInput:
    return parse_geojson(json.loads((TEST_POLYGONS / name).read_text(encoding="utf-8")))


def test_valid_polygon_in_area_crs_keeps_its_area() -> None:
    result = prepare_site_geometry(box(0, 0, 100, 200), AREA_CRS)

    assert result.area == pytest.approx(20_000.0)


def test_polygon_is_reprojected_to_area_crs() -> None:
    site = _load("inside_very_high.geojson")

    result = prepare_site_geometry(site.geometry, site.crs)

    assert result.area == pytest.approx(160_000.0, rel=0.001)
    assert result.bounds[0] > 200_000


def test_same_polygon_in_two_crs_gives_the_same_area() -> None:
    wgs84 = _load("inside_very_high.geojson")
    state_plane = _load("inside_very_high_epsg2229.geojson")

    area_wgs84 = prepare_site_geometry(wgs84.geometry, wgs84.crs).area
    area_state_plane = prepare_site_geometry(state_plane.geometry, state_plane.crs).area

    assert area_state_plane == pytest.approx(area_wgs84, rel=0.0001)


def test_wgs84_input_uses_a_null_datum_shift_to_nad83() -> None:
    # Regresión: PROJ 9.7 (QGIS 4) elegía "NAD83 to WGS 84 (54)" y PROJ 9.8 (pip)
    # la (1), con 12 cm de diferencia. La política fija es el desplazamiento nulo.
    point_square = box(-117.2059, 34.2563, -117.2057, 34.2565)

    result = prepare_site_geometry(point_square, WEB_CRS)

    assert result.centroid.x == pytest.approx(257_266.006, abs=0.01)
    assert result.centroid.y == pytest.approx(-413_931.164, abs=0.01)


def test_wgs84_based_projected_crs_is_accepted() -> None:
    utm_square = box(500_000, 3_790_000, 500_400, 3_790_400)

    result = prepare_site_geometry(utm_square, "EPSG:32611")

    assert result.area == pytest.approx(160_000.0, rel=0.01)


def test_self_intersection_is_rejected_with_its_location() -> None:
    site = _load("invalid_self_intersection.geojson")

    with pytest.raises(InvalidGeometryError, match="Self-intersection"):
        prepare_site_geometry(site.geometry, site.crs)


def test_repeated_points_are_repaired() -> None:
    polygon = Polygon([(0, 0), (10, 0), (10, 0), (10, 10), (0, 10), (0, 0)])

    result = prepare_site_geometry(polygon, AREA_CRS)

    assert isinstance(result, Polygon)
    assert len(result.exterior.coords) == 5


def test_clockwise_ring_is_accepted() -> None:
    clockwise = Polygon([(0, 0), (0, 10), (10, 10), (10, 0), (0, 0)])

    result = prepare_site_geometry(clockwise, AREA_CRS)

    assert isinstance(result, Polygon)
    assert result.exterior.is_ccw
    assert result.area == pytest.approx(100.0)


def test_multipolygon_is_accepted() -> None:
    parts = MultiPolygon([box(0, 0, 1, 1), box(5, 5, 6, 6)])

    assert prepare_site_geometry(parts, AREA_CRS).area == pytest.approx(2.0)


def test_empty_geometry_is_rejected() -> None:
    with pytest.raises(InvalidGeometryError, match="empty"):
        prepare_site_geometry(Polygon(), AREA_CRS)


def test_non_polygon_is_rejected() -> None:
    with pytest.raises(InvalidGeometryError, match="LineString"):
        prepare_site_geometry(LineString([(0, 0), (1, 1)]), AREA_CRS)


def test_unknown_crs_is_rejected() -> None:
    with pytest.raises(InvalidGeometryError, match="EPSG:999999"):
        prepare_site_geometry(box(0, 0, 1, 1), "EPSG:999999")


def _feature(geometry: dict[str, Any]) -> dict[str, Any]:
    return {"type": "Feature", "properties": {}, "geometry": geometry}


SQUARE = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}


def test_parse_geojson_defaults_to_wgs84() -> None:
    site = parse_geojson({"type": "FeatureCollection", "features": [_feature(SQUARE)]})

    assert site.crs == WEB_CRS
    assert site.geometry.area == pytest.approx(1.0)


def test_parse_geojson_reads_legacy_crs_member() -> None:
    site = _load("inside_very_high_epsg2229.geojson")

    assert site.crs == "EPSG:2229"


def test_parse_geojson_accepts_a_feature_or_a_bare_geometry() -> None:
    assert parse_geojson(_feature(SQUARE)).geometry.area == pytest.approx(1.0)
    assert parse_geojson(SQUARE).geometry.area == pytest.approx(1.0)


def test_parse_geojson_rejects_several_features() -> None:
    collection = {"type": "FeatureCollection", "features": [_feature(SQUARE), _feature(SQUARE)]}

    with pytest.raises(InvalidGeometryError, match="exactly one"):
        parse_geojson(collection)


def test_parse_geojson_rejects_garbage() -> None:
    with pytest.raises(InvalidGeometryError, match="GeoJSON"):
        parse_geojson({"type": "Polygon", "coordinates": "nope"})


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        ({**SQUARE, "crs": "EPSG:4326"}, "'crs'"),
        ({**SQUARE, "crs": None}, "'crs'"),
        ({**SQUARE, "crs": {"type": "name", "properties": "EPSG:4326"}}, "'crs'"),
        ({**SQUARE, "crs": {"type": "name", "properties": {"name": 4326}}}, "'crs'"),
        ({"type": "FeatureCollection", "features": {"a": 1}}, "'features'"),
        ({"type": "FeatureCollection", "features": [1]}, "feature"),
        ({"type": "Feature", "geometry": "nope"}, "geometry"),
        ({"type": "Feature", "geometry": None}, "geometry"),
    ],
)
def test_parse_geojson_rejects_malformed_members(data: dict[str, Any], reason: str) -> None:
    """Regresión: estas entradas lanzaban AttributeError y colgaban QGIS Server."""
    with pytest.raises(InvalidGeometryError, match=reason):
        parse_geojson(data)


def test_swapped_latitude_and_longitude_get_a_clear_message() -> None:
    """Regresión: decía "Invalid Coordinate[inf inf]"."""
    swapped = Polygon([(34.25, -117.2), (34.25, -117.19), (34.26, -117.19), (34.26, -117.2)])

    with pytest.raises(InvalidGeometryError, match="longitude, latitude"):
        prepare_site_geometry(swapped, WEB_CRS)


def test_keep_polygonal_drops_lines_from_collections() -> None:
    collection = GeometryCollection([box(0, 0, 1, 1), LineString([(1, 1), (2, 2)])])

    result = keep_polygonal(collection)

    assert result is not None
    assert result.geom_type in {"Polygon", "MultiPolygon"}
    assert result.area == pytest.approx(1.0)


def test_keep_polygonal_returns_none_without_area() -> None:
    assert keep_polygonal(LineString([(0, 0), (1, 1)])) is None
