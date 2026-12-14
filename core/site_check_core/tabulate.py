"""Turn the result of an analysis into table rows.

Every output uses it (QGIS table, PDF, API) to show the same thing: one
row per hazard class and layer, plus a "No data" row when part of the
site is not covered by the layer.
"""

from dataclasses import dataclass

from site_check_core.overlay import LayerResult, SiteCheckResult

NO_DATA_CLASS = "No data"
"""Class for the part of the site without data in a layer (it does not mean "no risk")."""

_MIN_REPORTED_PCT = 1e-6
"""Under this %, it is floating-point noise and no "No data" row is reported."""


@dataclass(frozen=True)
class ResultRow:
    """A result row: one class of one layer, with its source and date."""

    layer_id: str
    layer_title: str
    hazard_class: str
    area_m2: float
    pct: float
    status: str
    publisher: str
    source_url: str
    downloaded_at: str


def result_rows(result: SiteCheckResult) -> tuple[ResultRow, ...]:
    """Return the rows of every layer, in the order of the result."""
    return tuple(row for layer in result.layers for row in _layer_rows(layer, result.site_area_m2))


def has_no_data(layer: LayerResult) -> bool:
    """Tell whether a noticeable part of the site is left without data in the layer."""
    return layer.no_data_pct > _MIN_REPORTED_PCT


def _layer_rows(layer: LayerResult, site_area_m2: float) -> list[ResultRow]:
    rows = [_row(layer, share.hazard_class, share.area_m2, share.pct) for share in layer.shares]
    if has_no_data(layer):
        no_data_area = site_area_m2 * layer.no_data_pct / 100
        rows.append(_row(layer, NO_DATA_CLASS, no_data_area, layer.no_data_pct))
    return rows


def _row(layer: LayerResult, hazard_class: str, area_m2: float, pct: float) -> ResultRow:
    info = layer.layer
    return ResultRow(
        layer_id=info.layer_id,
        layer_title=info.title,
        hazard_class=hazard_class,
        area_m2=area_m2,
        pct=pct,
        status=info.status,
        publisher=info.publisher,
        source_url=info.source_url,
        downloaded_at=info.downloaded_at.isoformat(),
    )
