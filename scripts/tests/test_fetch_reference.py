import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import geopandas as gpd
import pytest
from shapely.geometry import Polygon, box

from fetch_reference import (
    ArcGisLayerClient,
    FetchError,
    LayerRecord,
    build_manifest,
    chunked,
    clip_to_boundary,
    merge_manifest,
    parse_args,
)
from reference_sources import CITY_LIMITS, FHSZ_SRA

AREA_CRS = "EPSG:3310"


def test_chunked_splits_ids_in_fixed_size_groups() -> None:
    assert chunked([1, 2, 3, 4, 5], size=2) == [[1, 2], [3, 4], [5]]


def test_chunked_rejects_non_positive_size() -> None:
    with pytest.raises(ValueError):
        chunked([1], size=0)


def test_clip_to_boundary_repairs_reprojects_and_clips() -> None:
    bowtie = Polygon([(0, 0), (2, 2), (2, 0), (0, 2), (0, 0)])
    outside = box(10, 10, 11, 11)
    layer = gpd.GeoDataFrame({"zone": ["A", "B"]}, geometry=[bowtie, outside], crs=AREA_CRS)
    boundary = gpd.GeoDataFrame(geometry=[box(0, 0, 1, 2)], crs=AREA_CRS)

    clipped = clip_to_boundary(layer, boundary, target_crs=AREA_CRS)

    assert list(clipped["zone"]) == ["A"]
    assert clipped.geometry.is_valid.all()
    assert clipped.crs == AREA_CRS
    assert clipped.geometry.area.sum() == pytest.approx(1.0)


def test_build_manifest_records_source_date_and_crs() -> None:
    record = LayerRecord(
        source=FHSZ_SRA,
        file_name="fhsz_sra.gpkg",
        feature_count=42,
        crs=AREA_CRS,
        downloaded_at=datetime(2026, 12, 2, tzinfo=UTC),
    )

    manifest = build_manifest(region_name="Test County", records=[record])

    entry = manifest["layers"]["fhsz_sra"]
    assert entry["publisher"] == "CAL FIRE / OSFM"
    assert entry["source_url"] == FHSZ_SRA.layer_url
    assert entry["downloaded_at"] == "2026-12-02T00:00:00+00:00"
    assert entry["crs"] == AREA_CRS
    assert entry["feature_count"] == 42
    assert entry["status"] == "adopted"
    assert entry["class_field"] == "FHSZ_Description"
    assert manifest["region"] == "Test County"
    json.dumps(manifest)


def _record(source: Any, downloaded_at: datetime) -> LayerRecord:
    return LayerRecord(
        source=source,
        file_name=f"{source.layer_id}.gpkg",
        feature_count=1,
        crs=AREA_CRS,
        downloaded_at=downloaded_at,
    )


def test_merge_manifest_adds_or_replaces_only_the_fetched_layers() -> None:
    old = datetime(2026, 12, 3, tzinfo=UTC)
    existing = build_manifest(region_name="Test County", records=[_record(FHSZ_SRA, old)])

    merged = merge_manifest(existing, [_record(CITY_LIMITS, datetime(2026, 12, 14, tzinfo=UTC))])

    assert list(merged["layers"]) == ["fhsz_sra", "city_limits"]
    assert merged["layers"]["fhsz_sra"] == existing["layers"]["fhsz_sra"]
    assert merged["layers"]["city_limits"]["class_field"] == "CITY"
    assert merged["layers"]["city_limits"]["downloaded_at"] == "2026-12-14T00:00:00+00:00"
    assert merged["region"] == "Test County"


def test_only_accepts_the_known_layer_ids() -> None:
    assert parse_args(["--only", "city_limits"]).only == ["city_limits"]
    assert parse_args([]).only is None
    with pytest.raises(SystemExit):
        parse_args(["--only", "nope"])


@dataclass
class FakeResponse:
    payload: dict[str, Any]

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self.payload


@dataclass
class FakeSession:
    responses: list[dict[str, Any]]
    calls: list[dict[str, Any]] = field(default_factory=list)

    def post(self, url: str, data: dict[str, Any], timeout: float) -> FakeResponse:
        self.calls.append({"url": url, "data": data})
        return FakeResponse(self.responses.pop(0))


def _feature(object_id: int) -> dict[str, Any]:
    return {
        "type": "Feature",
        "id": object_id,
        "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
        "properties": {"FHSZ": 3},
    }


def test_client_fetches_features_in_chunks_of_object_ids() -> None:
    session = FakeSession(
        responses=[
            {"objectIdFieldName": "OBJECTID", "objectIds": [3, 1, 2]},
            {"type": "FeatureCollection", "features": [_feature(1), _feature(2)]},
            {"type": "FeatureCollection", "features": [_feature(3)]},
        ]
    )
    client = ArcGisLayerClient(session=session, chunk_size=2)

    frame = client.fetch(FHSZ_SRA, bounds=(0.0, 0.0, 1.0, 1.0))

    assert len(frame) == 3
    assert frame.crs == "EPSG:4326"
    assert session.calls[1]["data"]["objectIds"] == "1,2"
    assert session.calls[2]["data"]["objectIds"] == "3"


def test_client_filters_by_the_source_where_clause() -> None:
    session = FakeSession(
        responses=[
            {"objectIdFieldName": "OBJECTID", "objectIds": [1]},
            {"type": "FeatureCollection", "features": [_feature(1)]},
        ]
    )

    ArcGisLayerClient(session=session).fetch(CITY_LIMITS, bounds=(0.0, 0.0, 1.0, 1.0))

    assert session.calls[0]["data"]["where"] == "COUNTY='San Bernardino County'"


def test_sources_without_a_filter_fetch_everything_in_the_bounds() -> None:
    assert FHSZ_SRA.where == "1=1"


def test_client_raises_fetch_error_when_features_are_missing() -> None:
    session = FakeSession(
        responses=[
            {"objectIdFieldName": "OBJECTID", "objectIds": [1, 2]},
            {"type": "FeatureCollection", "features": [_feature(1)]},
        ]
    )
    client = ArcGisLayerClient(session=session, chunk_size=2)

    with pytest.raises(FetchError, match="expected 2 features, got 1"):
        client.fetch(FHSZ_SRA, bounds=(0.0, 0.0, 1.0, 1.0))


def test_client_raises_fetch_error_on_service_error() -> None:
    session = FakeSession(responses=[{"error": {"code": 500, "message": "boom"}}])
    client = ArcGisLayerClient(session=session, chunk_size=2)

    with pytest.raises(FetchError, match="boom"):
        client.fetch(FHSZ_SRA, bounds=(0.0, 0.0, 1.0, 1.0))


def test_client_raises_fetch_error_when_nothing_matches() -> None:
    session = FakeSession(responses=[{"objectIdFieldName": "OBJECTID", "objectIds": None}])
    client = ArcGisLayerClient(session=session, chunk_size=2)

    with pytest.raises(FetchError, match="no features"):
        client.fetch(FHSZ_SRA, bounds=(0.0, 0.0, 1.0, 1.0))
