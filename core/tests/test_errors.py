import pytest

from site_check_core.errors import (
    InvalidGeometryError,
    LayerUnavailableError,
    OutOfRegionError,
    SiteCheckError,
    SiteTooLargeError,
    SiteTooSmallError,
)


@pytest.mark.parametrize(
    "error_type",
    [
        InvalidGeometryError,
        OutOfRegionError,
        LayerUnavailableError,
        SiteTooLargeError,
        SiteTooSmallError,
    ],
)
def test_domain_errors_share_a_common_base(error_type: type[SiteCheckError]) -> None:
    assert issubclass(error_type, SiteCheckError)
    assert issubclass(SiteCheckError, Exception)


def test_invalid_geometry_error_keeps_reason() -> None:
    error = InvalidGeometryError("Self-intersection at (1, 2)")

    assert error.reason == "Self-intersection at (1, 2)"
    assert "Self-intersection" in str(error)


def test_out_of_region_error_names_the_region() -> None:
    error = OutOfRegionError(region_name="San Bernardino County, CA")

    assert error.region_name == "San Bernardino County, CA"
    assert "San Bernardino County, CA" in str(error)


def test_layer_unavailable_error_names_the_layer_and_cause() -> None:
    error = LayerUnavailableError(layer_id="fhsz_sra", cause="file not found")

    assert error.layer_id == "fhsz_sra"
    assert error.cause == "file not found"
    assert "fhsz_sra" in str(error)
    assert "file not found" in str(error)


def test_domain_errors_can_be_caught_by_base_type() -> None:
    with pytest.raises(SiteCheckError):
        raise LayerUnavailableError(layer_id="nfhl", cause="timeout")


def test_site_too_large_error_gives_both_areas_in_km2() -> None:
    error = SiteTooLargeError(area_m2=120_400_000.0, max_area_m2=50_000_000.0)

    assert error.area_m2 == 120_400_000.0
    assert error.max_area_m2 == 50_000_000.0
    assert str(error) == "The site is 120.4 km², larger than the 50 km² maximum"


def test_site_too_small_error_gives_both_areas_in_m2() -> None:
    error = SiteTooSmallError(area_m2=0.000123, min_area_m2=1.0)

    assert error.area_m2 == 0.000123
    assert error.min_area_m2 == 1.0
    assert str(error) == "The site is 0.00012 m², smaller than the 1 m² minimum"
