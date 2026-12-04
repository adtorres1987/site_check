"""Convierte el resultado de un análisis en filas de tabla.

Lo usan todas las salidas (tabla de QGIS, PDF, API) para mostrar lo mismo: una
fila por clase de riesgo y capa, más una fila "No data" cuando parte del
terreno no está cubierta por la capa.
"""

from dataclasses import dataclass

from site_check_core.overlay import LayerResult, SiteCheckResult

NO_DATA_CLASS = "No data"
"""Clase para la parte del terreno sin datos en una capa (no significa "sin riesgo")."""

_MIN_REPORTED_PCT = 1e-6
"""Por debajo de este % se considera ruido de punto flotante y no se reporta "No data"."""


@dataclass(frozen=True)
class ResultRow:
    """Una fila de resultado: una clase de una capa, con su fuente y fecha."""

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
    """Devuelve las filas de todas las capas, en el orden del resultado."""
    return tuple(row for layer in result.layers for row in _layer_rows(layer, result.site_area_m2))


def has_no_data(layer: LayerResult) -> bool:
    """Indica si una parte apreciable del terreno queda sin datos en la capa."""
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
