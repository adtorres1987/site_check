from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pytest
from shapely.geometry import box
from shapely.geometry.base import BaseGeometry

from site_check_core.errors import (
    InvalidGeometryError,
    OutOfRegionError,
    SiteTooLargeError,
    SiteTooSmallError,
)
from site_check_core.geometry import SiteInput
from site_check_core.layers import CITY_LAYER_ID, REGION_LAYER_ID, LayerInfo, LayerRegistry
from site_check_core.overlay import analyze_site, calculate_affected_area_pct, check_site_area
from site_check_core.settings import AREA_CRS, MAX_SITE_AREA_ENV, MIN_SITE_AREA_ENV
from site_check_core.sources import HazardZone


def _zone(hazard_class: str, geometry: BaseGeometry) -> HazardZone:
    return HazardZone(hazard_class=hazard_class, geometry=geometry)


def _shares(site: BaseGeometry, zones: list[HazardZone]) -> dict[str, float]:
    return {share.hazard_class: share.pct for share in calculate_affected_area_pct(site, zones)}


def test_site_fully_inside_one_class_is_100_pct() -> None:
    assert _shares(box(2, 2, 4, 4), [_zone("Very High", box(0, 0, 10, 10))]) == {
        "Very High": pytest.approx(100.0)
    }


def test_site_split_between_two_classes() -> None:
    zones = [_zone("High", box(0, 0, 5, 10)), _zone("Very High", box(5, 0, 10, 10))]

    assert _shares(box(2, 0, 8, 10), zones) == {
        "High": pytest.approx(50.0),
        "Very High": pytest.approx(50.0),
    }


def test_overlapping_zones_of_one_class_are_not_double_counted() -> None:
    zones = [_zone("AE", box(0, 0, 6, 10)), _zone("AE", box(4, 0, 10, 10))]

    assert _shares(box(0, 0, 10, 10), zones) == {"AE": pytest.approx(100.0)}


def test_shares_report_area_in_square_meters() -> None:
    (share,) = calculate_affected_area_pct(box(0, 0, 10, 10), [_zone("X", box(0, 0, 5, 10))])

    assert share.area_m2 == pytest.approx(50.0)


def test_shares_keep_the_piece_of_the_site_in_each_class() -> None:
    (share,) = calculate_affected_area_pct(box(0, 0, 10, 10), [_zone("X", box(5, 0, 20, 10))])

    assert share.geometry.equals(box(5, 0, 10, 10))


def test_share_geometry_drops_lines_from_zones_touching_the_edge() -> None:
    zones = [_zone("X", box(0, 0, 5, 10)), _zone("X", box(10, 0, 20, 10))]

    (share,) = calculate_affected_area_pct(box(0, 0, 10, 10), zones)

    assert share.geometry.geom_type == "Polygon"


def test_shares_are_sorted_by_percentage_descending() -> None:
    zones = [_zone("Low", box(0, 0, 2, 10)), _zone("High", box(2, 0, 10, 10))]

    classes = [
        share.hazard_class for share in calculate_affected_area_pct(box(0, 0, 10, 10), zones)
    ]

    assert classes == ["High", "Low"]


def test_no_zones_returns_no_shares() -> None:
    assert calculate_affected_area_pct(box(0, 0, 1, 1), []) == ()


def _layer(layer_id: str) -> LayerInfo:
    return LayerInfo(
        layer_id=layer_id,
        title=layer_id,
        publisher="Test",
        source_url="https://example.org",
        info_url="https://example.org",
        status="effective",
        notes="",
        class_field="CLASS",
        path=Path(f"{layer_id}.gpkg"),
        layer_name=layer_id,
        crs=AREA_CRS,
        feature_count=0,
        downloaded_at=datetime(2026, 12, 2, tzinfo=UTC),
    )


REGISTRY = LayerRegistry(
    region_name="Test County",
    layers=(_layer(REGION_LAYER_ID), _layer("fire"), _layer("flood")),
)


@dataclass
class FakeSource:
    region: BaseGeometry = field(default_factory=lambda: box(0, 0, 1000, 1000))
    zones: dict[str, list[HazardZone]] = field(default_factory=dict)

    def region_boundary(self) -> BaseGeometry:
        return self.region

    def zones_intersecting(self, layer: LayerInfo, area: BaseGeometry) -> list[HazardZone]:
        return [
            zone for zone in self.zones.get(layer.layer_id, []) if zone.geometry.intersects(area)
        ]


def _site(geometry: BaseGeometry) -> SiteInput:
    return SiteInput(geometry=geometry, crs=AREA_CRS)


def test_analyze_site_reports_every_hazard_layer_in_order() -> None:
    source = FakeSource(zones={"fire": [_zone("Very High", box(0, 0, 100, 100))]})

    result = analyze_site(_site(box(10, 10, 20, 20)), source, REGISTRY)

    assert result.region_name == "Test County"
    assert result.site_area_m2 == pytest.approx(100.0)
    assert [layer.layer.layer_id for layer in result.layers] == ["fire", "flood"]
    assert result.layers[0].shares[0].pct == pytest.approx(100.0)
    assert result.layers[1].shares == ()


def test_analyze_site_reports_the_share_without_data() -> None:
    source = FakeSource(zones={"flood": [_zone("X", box(0, 0, 15, 100))]})

    flood = analyze_site(_site(box(10, 10, 20, 20)), source, REGISTRY).layers[1]

    assert flood.covered_pct == pytest.approx(50.0)
    assert flood.no_data_pct == pytest.approx(50.0)


CITY_REGISTRY = LayerRegistry(
    region_name="Test County",
    layers=(_layer(REGION_LAYER_ID), _layer("fire"), _layer(CITY_LAYER_ID)),
)


def test_analyze_site_names_the_cities_of_the_site() -> None:
    cities = [_zone("Fontana", box(0, 0, 13, 100)), _zone("Unincorporated", box(13, 0, 1000, 100))]
    source = FakeSource(zones={CITY_LAYER_ID: cities})

    result = analyze_site(_site(box(10, 10, 20, 20)), source, CITY_REGISTRY)

    assert [layer.layer.layer_id for layer in result.layers] == ["fire"]
    assert result.city is not None
    assert result.city.layer.layer_id == CITY_LAYER_ID
    shares = {share.hazard_class: share.pct for share in result.city.shares}
    assert shares == {
        "Unincorporated Test County": pytest.approx(70.0),
        "Fontana": pytest.approx(30.0),
    }


def test_analyze_site_without_a_city_layer_has_no_city() -> None:
    assert analyze_site(_site(box(10, 10, 20, 20)), FakeSource(), REGISTRY).city is None


def test_site_outside_the_region_raises() -> None:
    with pytest.raises(OutOfRegionError, match="Test County"):
        analyze_site(_site(box(2000, 2000, 2010, 2010)), FakeSource(), REGISTRY)


def test_site_partly_outside_the_region_beyond_tolerance_raises() -> None:
    with pytest.raises(OutOfRegionError):
        analyze_site(_site(box(990, 10, 1010, 20)), FakeSource(), REGISTRY)


def test_site_within_tolerance_of_the_region_edge_is_accepted() -> None:
    result = analyze_site(_site(box(0, 10, 1000.5, 20)), FakeSource(), REGISTRY)

    assert result.site_area_m2 == pytest.approx(10_005.0)


def test_invalid_site_raises_before_reading_layers() -> None:
    ring_line = box(0, 0, 1, 1).boundary

    with pytest.raises(InvalidGeometryError):
        analyze_site(_site(ring_line), FakeSource(), REGISTRY)


def test_site_at_the_area_limit_is_accepted() -> None:
    check_site_area(box(0, 0, 10, 10), min_area_m2=1.0, max_area_m2=100.0)


def test_site_over_the_area_limit_raises() -> None:
    with pytest.raises(SiteTooLargeError) as caught:
        check_site_area(box(0, 0, 10, 11), min_area_m2=1.0, max_area_m2=100.0)

    assert caught.value.area_m2 == pytest.approx(110.0)


def test_large_site_raises_before_reading_the_region_or_layers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(MAX_SITE_AREA_ENV, "0.0001")  # 100 m²
    far_away = FakeSource(region=box(5000, 5000, 5001, 5001))

    with pytest.raises(SiteTooLargeError):
        analyze_site(_site(box(0, 0, 20, 20)), far_away, REGISTRY)


def test_site_at_the_minimum_area_is_accepted() -> None:
    check_site_area(box(0, 0, 1, 1), min_area_m2=1.0, max_area_m2=100.0)


def test_site_under_the_minimum_area_raises() -> None:
    with pytest.raises(SiteTooSmallError) as caught:
        check_site_area(box(0, 0, 0.5, 1), min_area_m2=1.0, max_area_m2=100.0)

    assert caught.value.area_m2 == pytest.approx(0.5)


def test_small_site_raises_before_reading_the_region_or_layers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(MIN_SITE_AREA_ENV, "1000")
    far_away = FakeSource(region=box(5000, 5000, 5001, 5001))

    with pytest.raises(SiteTooSmallError):
        analyze_site(_site(box(0, 0, 20, 20)), far_away, REGISTRY)
