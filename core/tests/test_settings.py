from pathlib import Path

import pytest

from site_check_core import settings


def test_area_crs_is_california_albers() -> None:
    assert settings.AREA_CRS == "EPSG:3310"


def test_web_crs_is_wgs84() -> None:
    assert settings.WEB_CRS == "EPSG:4326"


def test_region_is_san_bernardino_county() -> None:
    assert settings.REGION.county_geoid == "06071"
    assert "San Bernardino" in settings.REGION.name


def test_reference_data_dir_defaults_to_repo_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(settings.REFERENCE_DATA_DIR_ENV, raising=False)

    path = settings.reference_data_dir()

    assert path.parts[-2:] == ("data", "reference")


def test_reference_data_dir_can_be_overridden(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv(settings.REFERENCE_DATA_DIR_ENV, str(tmp_path))

    assert settings.reference_data_dir() == tmp_path
