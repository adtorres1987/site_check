from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import box

from site_check_core import sources
from site_check_core.errors import LayerUnavailableError
from site_check_core.layers import REGION_LAYER_ID, LayerInfo, LayerRegistry
from site_check_core.settings import AREA_CRS
from site_check_core.sources import GeoPackageLayerSource, HazardZone


def _layer_info(path: Path, layer_id: str, class_field: str) -> LayerInfo:
    return LayerInfo(
        layer_id=layer_id,
        title=layer_id,
        publisher="Test",
        source_url="https://example.org",
        info_url="https://example.org",
        status="effective",
        notes="",
        class_field=class_field,
        path=path,
        layer_name=layer_id,
        crs=AREA_CRS,
        feature_count=0,
        downloaded_at=datetime(2026, 12, 2, tzinfo=UTC),
    )


@pytest.fixture
def registry(tmp_path: Path) -> LayerRegistry:
    zones = gpd.GeoDataFrame(
        {"FLD_ZONE": ["AE", "X", "D"]},
        geometry=[box(0, 0, 10, 10), box(10, 0, 20, 10), box(100, 100, 110, 110)],
        crs=AREA_CRS,
    )
    zones.to_file(tmp_path / "flood.gpkg", layer="flood", driver="GPKG")
    region = gpd.GeoDataFrame({"NAME": ["Test"]}, geometry=[box(-50, -50, 200, 200)], crs=AREA_CRS)
    region.to_file(tmp_path / "region.gpkg", layer=REGION_LAYER_ID, driver="GPKG")
    return LayerRegistry(
        region_name="Test",
        layers=(
            _layer_info(tmp_path / "region.gpkg", REGION_LAYER_ID, ""),
            _layer_info(tmp_path / "flood.gpkg", "flood", "FLD_ZONE"),
        ),
    )


def test_zones_intersecting_returns_class_and_geometry(registry: LayerRegistry) -> None:
    source = GeoPackageLayerSource(registry)

    zones = source.zones_intersecting(registry.get("flood"), box(5, 2, 15, 8))

    assert sorted(zone.hazard_class for zone in zones) == ["AE", "X"]
    assert all(isinstance(zone, HazardZone) for zone in zones)
    assert sum(zone.geometry.area for zone in zones) == pytest.approx(200.0)


def test_zones_touching_only_the_bounding_box_are_excluded(registry: LayerRegistry) -> None:
    source = GeoPackageLayerSource(registry)
    # Franjas izquierda y superior: su envolvente cubre la zona X, pero no la toca.
    l_shape = box(0, 0, 30, 30).difference(box(1, 0, 30, 29))

    zones = source.zones_intersecting(registry.get("flood"), l_shape)

    assert [zone.hazard_class for zone in zones] == ["AE"]


def test_zones_far_away_return_empty(registry: LayerRegistry) -> None:
    source = GeoPackageLayerSource(registry)

    assert source.zones_intersecting(registry.get("flood"), box(500, 500, 510, 510)) == []


def test_region_boundary_is_read_from_the_region_layer(registry: LayerRegistry) -> None:
    boundary = GeoPackageLayerSource(registry).region_boundary()

    assert boundary.area == pytest.approx(250.0 * 250.0)


def test_missing_file_raises_layer_unavailable(registry: LayerRegistry, tmp_path: Path) -> None:
    missing = replace(registry.get("flood"), path=tmp_path / "missing.gpkg")

    with pytest.raises(LayerUnavailableError, match="flood"):
        GeoPackageLayerSource(registry).zones_intersecting(missing, box(0, 0, 1, 1))


def test_missing_class_field_raises_layer_unavailable(registry: LayerRegistry) -> None:
    wrong_field = replace(registry.get("flood"), class_field="NOT_A_FIELD")

    with pytest.raises(LayerUnavailableError, match="NOT_A_FIELD"):
        GeoPackageLayerSource(registry).zones_intersecting(wrong_field, box(0, 0, 1, 1))


def test_layer_in_unexpected_crs_raises_layer_unavailable(registry: LayerRegistry) -> None:
    wrong_crs = replace(registry.get("flood"), crs="EPSG:4326")

    with pytest.raises(LayerUnavailableError, match="EPSG:4326"):
        GeoPackageLayerSource(registry).zones_intersecting(wrong_crs, box(0, 0, 1, 1))


def test_region_boundary_is_read_once_per_source(
    registry: LayerRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = GeoPackageLayerSource(registry)
    first = source.region_boundary()
    region_file = registry.region_layer().path
    monkeypatch.setattr(sources, "_read_layer", _fail_if_called)
    region_file.unlink()

    assert source.region_boundary().equals(first)


def _fail_if_called(*_: object, **__: object) -> None:
    raise AssertionError("the region boundary was read again")
