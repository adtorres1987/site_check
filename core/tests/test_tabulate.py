from datetime import UTC, datetime
from pathlib import Path

import pytest
from shapely.geometry import box

from site_check_core.layers import LayerInfo
from site_check_core.overlay import ClassShare, LayerResult, SiteCheckResult
from site_check_core.settings import AREA_CRS
from site_check_core.tabulate import NO_DATA_CLASS, result_rows


def _layer(layer_id: str) -> LayerInfo:
    return LayerInfo(
        layer_id=layer_id,
        title=f"Title {layer_id}",
        publisher="CAL FIRE / OSFM",
        source_url=f"https://example.org/{layer_id}",
        info_url="https://example.org",
        status="adopted",
        notes="",
        class_field="CLASS",
        path=Path(f"{layer_id}.gpkg"),
        layer_name=layer_id,
        crs=AREA_CRS,
        feature_count=0,
        downloaded_at=datetime(2026, 12, 2, 0, 58, tzinfo=UTC),
    )


def _share(hazard_class: str, pct: float) -> ClassShare:
    return ClassShare(hazard_class=hazard_class, area_m2=pct, pct=pct, geometry=box(0, 0, 1, 1))


def _result(*layers: LayerResult) -> SiteCheckResult:
    return SiteCheckResult(
        site_geometry=box(0, 0, 10, 10), site_area_m2=100.0, region_name="Test", layers=layers
    )


def test_one_row_per_class_with_source_and_date() -> None:
    fire = LayerResult(
        layer=_layer("fire"), shares=(_share("Very High", 100.0),), covered_pct=100.0
    )

    (row,) = result_rows(_result(fire))

    assert row.layer_id == "fire"
    assert row.layer_title == "Title fire"
    assert row.hazard_class == "Very High"
    assert row.pct == 100.0
    assert row.area_m2 == 100.0
    assert row.status == "adopted"
    assert row.publisher == "CAL FIRE / OSFM"
    assert row.source_url == "https://example.org/fire"
    assert row.downloaded_at == "2026-12-02T00:58:00+00:00"


def test_uncovered_part_is_reported_as_no_data() -> None:
    flood = LayerResult(layer=_layer("flood"), shares=(_share("X", 30.0),), covered_pct=30.0)

    rows = result_rows(_result(flood))

    assert [(row.hazard_class, row.pct) for row in rows] == [
        ("X", 30.0),
        (NO_DATA_CLASS, pytest.approx(70.0)),
    ]
    assert rows[1].area_m2 == pytest.approx(70.0)


def test_layer_without_any_zone_is_fully_no_data() -> None:
    lra = LayerResult(layer=_layer("lra"), shares=(), covered_pct=0.0)

    (row,) = result_rows(_result(lra))

    assert row.hazard_class == NO_DATA_CLASS
    assert row.pct == pytest.approx(100.0)


def test_rows_follow_layer_order() -> None:
    first = LayerResult(layer=_layer("a"), shares=(_share("1", 100.0),), covered_pct=100.0)
    second = LayerResult(layer=_layer("b"), shares=(_share("2", 100.0),), covered_pct=100.0)

    assert [row.layer_id for row in result_rows(_result(first, second))] == ["a", "b"]
