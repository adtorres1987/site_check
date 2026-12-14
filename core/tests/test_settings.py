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


def test_max_site_area_defaults_to_50_km2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(settings.MAX_SITE_AREA_ENV, raising=False)

    assert settings.max_site_area_m2() == pytest.approx(50_000_000.0)


def test_max_site_area_can_be_overridden_in_km2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(settings.MAX_SITE_AREA_ENV, "12.5")

    assert settings.max_site_area_m2() == pytest.approx(12_500_000.0)


@pytest.mark.parametrize("value", ["abc", "0", "-3", "nan", "inf"])
def test_max_site_area_rejects_a_bad_override(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv(settings.MAX_SITE_AREA_ENV, value)

    with pytest.raises(ValueError, match=settings.MAX_SITE_AREA_ENV):
        settings.max_site_area_m2()


def test_min_site_area_defaults_to_1_m2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(settings.MIN_SITE_AREA_ENV, raising=False)

    assert settings.min_site_area_m2() == pytest.approx(1.0)


def test_min_site_area_can_be_overridden_in_m2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(settings.MIN_SITE_AREA_ENV, "100")

    assert settings.min_site_area_m2() == pytest.approx(100.0)


@pytest.mark.parametrize("value", ["abc", "0", "-3", "nan", "inf"])
def test_min_site_area_rejects_a_bad_override(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv(settings.MIN_SITE_AREA_ENV, value)

    with pytest.raises(ValueError, match=settings.MIN_SITE_AREA_ENV):
        settings.min_site_area_m2()


def test_cities_under_one_percent_of_the_site_are_not_named() -> None:
    assert settings.MIN_CITY_SHARE_PCT == 1.0
