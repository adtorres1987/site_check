import io
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pypdf import PdfReader
from shapely.geometry import Polygon

from site_check_core.geometry import parse_geojson
from site_check_core.layers import load_manifest
from site_check_core.overlay import ClassShare, SiteCheckResult, analyze_site
from site_check_core.report import (
    FIRE_LAYERS_NOTICE,
    NO_DATA_NOTICE,
    SiteReport,
    build_report,
    build_reports,
    city_line,
)
from site_check_core.sources import GeoPackageLayerSource

TEST_POLYGONS = Path(__file__).resolve().parents[2] / "data" / "test_polygons"
GENERATED_AT = datetime(2026, 12, 3, 18, 30, tzinfo=UTC)


def _result(name: str) -> SiteCheckResult:
    registry = load_manifest(TEST_POLYGONS / "fixtures" / "manifest.json")
    site = parse_geojson(json.loads((TEST_POLYGONS / name).read_text(encoding="utf-8")))
    return analyze_site(site, GeoPackageLayerSource(registry), registry)


def _text(pdf: bytes) -> str:
    reader = PdfReader(io.BytesIO(pdf))
    return "\n".join(page.extract_text() for page in reader.pages)


@pytest.fixture(scope="module")
def border_report() -> str:
    pdf = build_report(_result("border_high_very_high.geojson"), "Test parcel", GENERATED_AT)
    return _text(pdf)


def test_report_is_a_readable_pdf() -> None:
    pdf = build_report(_result("inside_very_high.geojson"), "Parcel", GENERATED_AT)

    assert pdf.startswith(b"%PDF")
    assert len(PdfReader(io.BytesIO(pdf)).pages) >= 1


def test_header_names_the_site_region_area_and_date(border_report: str) -> None:
    assert "Test parcel" in border_report
    assert "San Bernardino County, CA" in border_report
    assert "16.00 ha" in border_report
    assert "39.54 acres" in border_report
    assert "2026-12-03 18:30 UTC" in border_report


def test_header_names_the_city(border_report: str) -> None:
    assert "City: Unincorporated San Bernardino County, CA" in border_report


def test_sources_and_notices_include_the_city_layer(border_report: str) -> None:
    flattened = " ".join(border_report.split())
    assert "California Department of Tax and Fee Administration (CDTFA)" in flattened
    assert "they are not precise legal city limits" in flattened


def _share(name: str, pct: float) -> ClassShare:
    return ClassShare(hazard_class=name, area_m2=pct, pct=pct, geometry=Polygon())


def test_city_line_names_one_city_without_a_percentage() -> None:
    assert city_line([_share("Fontana", 100.0)]) == "Fontana"


def test_city_line_gives_the_percentage_of_each_city() -> None:
    shares = [_share("Fontana", 80.0), _share("Rialto", 20.0)]

    assert city_line(shares) == "Fontana (80.0%), Rialto (20.0%)"


def test_city_line_skips_slivers_under_one_percent() -> None:
    assert city_line([_share("Fontana", 99.7), _share("Rialto", 0.3)]) == "Fontana"
    assert city_line([_share("Rialto", 0.3)]) == ""


def test_report_without_a_city_layer_has_no_city_line() -> None:
    result = replace(_result("border_high_very_high.geojson"), city=None)

    assert "City:" not in _text(build_report(result, "Parcel", GENERATED_AT))


def test_table_lists_each_class_with_its_percentage(border_report: str) -> None:
    assert "Very High" in border_report
    assert "High" in border_report
    assert "50.00%" in border_report


def test_uncovered_layers_show_no_data(border_report: str) -> None:
    assert "No data" in border_report
    assert NO_DATA_NOTICE in " ".join(border_report.split())


def test_legend_skips_no_data_when_layer_covers_the_site(border_report: str) -> None:
    assert "No data: 0.00%" not in border_report


def test_sources_include_publisher_status_date_and_url(border_report: str) -> None:
    flattened = "".join(border_report.split())
    assert "CAL FIRE / OSFM" in border_report
    assert "recommended" in border_report
    assert "effective" in border_report
    assert "2026-12-03" in border_report
    assert "hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/28" in flattened


def test_layer_notes_are_printed_as_notices(border_report: str) -> None:
    flattened = " ".join(border_report.split())
    assert "check with the local jurisdiction whether it has been adopted" in flattened
    assert "must not be used for flood insurance" in flattened


def test_explains_why_there_are_two_fire_layers(border_report: str) -> None:
    assert FIRE_LAYERS_NOTICE in " ".join(border_report.split())


def test_skips_the_fire_layers_notice_without_both_fire_layers() -> None:
    result = _result("border_high_very_high.geojson")
    without_lra = tuple(layer for layer in result.layers if layer.layer.layer_id != "fhsz_lra")

    text = _text(build_report(replace(result, layers=without_lra), "Parcel", GENERATED_AT))

    assert FIRE_LAYERS_NOTICE not in " ".join(text.split())


def test_map_draws_the_class_colors() -> None:
    pdf = build_report(_result("border_high_very_high.geojson"), "Parcel", GENERATED_AT)

    assert b" rg " in pdf
    assert b"f*" in pdf or b"B*" in pdf


def test_long_reports_continue_on_new_pages() -> None:
    result = _result("inside_very_high.geojson")
    many_layers = replace(result, layers=result.layers * 12)

    pdf = build_report(many_layers, "Parcel", GENERATED_AT)

    assert len(PdfReader(io.BytesIO(pdf)).pages) > 1


def test_combined_report_starts_each_site_on_a_new_page() -> None:
    sites = [
        SiteReport("Parcel A", _result("inside_very_high.geojson")),
        SiteReport("Parcel B", _result("border_high_very_high.geojson")),
    ]

    reader = PdfReader(io.BytesIO(build_reports(sites, GENERATED_AT)))
    pages = [page.extract_text() for page in reader.pages]
    first_b = next(index for index, text in enumerate(pages) if "Parcel B" in text)

    assert "Parcel A" in pages[0]
    assert first_b > 0
    assert not any("Parcel A" in text for text in pages[first_b:])


def test_combined_report_needs_at_least_one_site() -> None:
    with pytest.raises(ValueError, match="at least one site"):
        build_reports([], GENERATED_AT)
