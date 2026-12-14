import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from site_check_core.errors import LayerUnavailableError
from site_check_core.layers import CITY_LAYER_ID, REGION_LAYER_ID, LayerRegistry, load_manifest


def _entry(layer_id: str, class_field: str) -> dict[str, Any]:
    return {
        "title": f"Title {layer_id}",
        "publisher": "Publisher",
        "source_url": f"https://example.org/{layer_id}",
        "info_url": "https://example.org/info",
        "status": "effective",
        "notes": "Some notes",
        "class_field": class_field,
        "file": f"{layer_id}.gpkg",
        "layer_name": layer_id,
        "crs": "EPSG:3310",
        "feature_count": 3,
        "downloaded_at": "2026-12-02T00:58:46+00:00",
    }


def _write_manifest(directory: Path, **overrides: Any) -> Path:
    manifest = {
        "manifest_version": 1,
        "region": "Test County",
        "layers": {
            REGION_LAYER_ID: _entry(REGION_LAYER_ID, ""),
            "fhsz_sra": _entry("fhsz_sra", "FHSZ_Description"),
            "nfhl_flood_zones": _entry("nfhl_flood_zones", "FLD_ZONE"),
        },
    }
    manifest.update(overrides)
    path = directory / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_load_manifest_reads_every_layer(tmp_path: Path) -> None:
    registry = load_manifest(_write_manifest(tmp_path))

    assert registry.region_name == "Test County"
    assert [layer.layer_id for layer in registry.layers] == [
        REGION_LAYER_ID,
        "fhsz_sra",
        "nfhl_flood_zones",
    ]


def test_layer_info_keeps_source_date_and_crs(tmp_path: Path) -> None:
    layer = load_manifest(_write_manifest(tmp_path)).get("fhsz_sra")

    assert layer.publisher == "Publisher"
    assert layer.source_url == "https://example.org/fhsz_sra"
    assert layer.downloaded_at == datetime(2026, 12, 2, 0, 58, 46, tzinfo=UTC)
    assert layer.crs == "EPSG:3310"
    assert layer.class_field == "FHSZ_Description"
    assert layer.path == tmp_path / "fhsz_sra.gpkg"


def test_hazard_layers_exclude_the_region_boundary(tmp_path: Path) -> None:
    registry = load_manifest(_write_manifest(tmp_path))

    assert [layer.layer_id for layer in registry.hazard_layers()] == [
        "fhsz_sra",
        "nfhl_flood_zones",
    ]
    assert registry.region_layer().layer_id == REGION_LAYER_ID


def test_city_layer_is_not_a_hazard_layer(tmp_path: Path) -> None:
    layers = {
        REGION_LAYER_ID: _entry(REGION_LAYER_ID, ""),
        "fhsz_sra": _entry("fhsz_sra", "FHSZ_Description"),
        CITY_LAYER_ID: _entry(CITY_LAYER_ID, "CITY"),
    }
    registry = load_manifest(_write_manifest(tmp_path, layers=layers))

    assert [layer.layer_id for layer in registry.hazard_layers()] == ["fhsz_sra"]
    city = registry.city_layer()
    assert city is not None
    assert city.class_field == "CITY"


def test_city_layer_is_optional(tmp_path: Path) -> None:
    assert load_manifest(_write_manifest(tmp_path)).city_layer() is None


def test_get_unknown_layer_raises(tmp_path: Path) -> None:
    registry = load_manifest(_write_manifest(tmp_path))

    with pytest.raises(LayerUnavailableError, match="pad_us"):
        registry.get("pad_us")


def test_missing_manifest_raises(tmp_path: Path) -> None:
    with pytest.raises(LayerUnavailableError, match="not found"):
        load_manifest(tmp_path / "manifest.json")


def test_malformed_manifest_raises(tmp_path: Path) -> None:
    path = tmp_path / "manifest.json"
    path.write_text("{not json", encoding="utf-8")

    with pytest.raises(LayerUnavailableError, match="malformed"):
        load_manifest(path)


def test_manifest_missing_a_field_raises(tmp_path: Path) -> None:
    path = _write_manifest(tmp_path)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    del manifest["layers"]["fhsz_sra"]["class_field"]
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(LayerUnavailableError, match="class_field"):
        load_manifest(path)


def test_unsupported_manifest_version_raises(tmp_path: Path) -> None:
    path = _write_manifest(tmp_path, manifest_version=99)

    with pytest.raises(LayerUnavailableError, match="version 99"):
        load_manifest(path)


def test_registry_without_region_layer_raises() -> None:
    registry = LayerRegistry(region_name="Empty", layers=())

    with pytest.raises(LayerUnavailableError, match=REGION_LAYER_ID):
        registry.region_layer()
