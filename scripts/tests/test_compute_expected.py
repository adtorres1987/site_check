import geopandas as gpd
import pytest
from shapely.geometry import box

from compute_expected import area_pct_by_class

AREA_CRS = "EPSG:3310"


def _layer(zones: list[str], geometries: list[object]) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame({"zone": zones}, geometry=geometries, crs=AREA_CRS)


def test_polygon_fully_inside_one_class_is_100_pct() -> None:
    layer = _layer(["Very High"], [box(0, 0, 10, 10)])

    assert area_pct_by_class(box(2, 2, 4, 4), layer, "zone") == {"Very High": 100.0}


def test_polygon_split_between_classes() -> None:
    layer = _layer(["High", "Very High"], [box(0, 0, 5, 10), box(5, 0, 10, 10)])

    result = area_pct_by_class(box(2, 0, 8, 10), layer, "zone")

    assert result == {"High": pytest.approx(50.0), "Very High": pytest.approx(50.0)}


def test_overlapping_features_of_same_class_are_not_double_counted() -> None:
    layer = _layer(["AE", "AE"], [box(0, 0, 6, 10), box(4, 0, 10, 10)])

    assert area_pct_by_class(box(0, 0, 10, 10), layer, "zone") == {"AE": 100.0}


def test_polygon_outside_layer_returns_empty() -> None:
    layer = _layer(["High"], [box(0, 0, 1, 1)])

    assert area_pct_by_class(box(5, 5, 6, 6), layer, "zone") == {}
