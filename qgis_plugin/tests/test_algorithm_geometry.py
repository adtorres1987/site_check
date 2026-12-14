import pytest

qgis_core = pytest.importorskip("qgis.core")

from site_check.algorithm import _to_shapely  # noqa: E402 (solo si QGIS está disponible)

QgsGeometry = qgis_core.QgsGeometry


def test_curved_type_without_curves_becomes_a_multipolygon() -> None:
    # Bug: the parcels from the county FeatureServer are exported as
    # MultiSurface without arcs and shapely failed with "Nonlinear geometry types".
    geometry = QgsGeometry.fromWkt("MultiSurface(((0 0, 10 0, 10 10, 0 10, 0 0)))")

    shape = _to_shapely(geometry)

    assert shape.geom_type == "MultiPolygon"
    assert shape.area == pytest.approx(100.0)


def test_real_arcs_are_turned_into_straight_segments() -> None:
    geometry = QgsGeometry.fromWkt(
        "CurvePolygon(CompoundCurve(CircularString(0 0, 1 1, 2 0),(2 0, 0 0)))"
    )

    shape = _to_shapely(geometry)

    assert shape.geom_type == "Polygon"
    assert shape.is_valid


def test_z_and_m_values_are_dropped() -> None:
    geometry = QgsGeometry.fromWkt("PolygonZM((0 0 5 1, 4 0 5 1, 4 4 5 1, 0 0 5 1))")

    assert not _to_shapely(geometry).has_z
