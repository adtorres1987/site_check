"""Reporte PDF de un análisis: resumen, mapa, tabla, fuentes y avisos.

El texto del reporte va en inglés (lo usan propietarios y profesionales en
California). Se escribe con `site_check_core.pdf`, sin dependencias externas.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry

from site_check_core.overlay import ClassShare, LayerResult, SiteCheckResult
from site_check_core.pdf import BLACK, Box, Color, PdfDocument, PdfPage, estimate_text_width
from site_check_core.settings import MIN_CITY_SHARE_PCT
from site_check_core.tabulate import NO_DATA_CLASS, ResultRow, has_no_data, result_rows

M2_PER_HECTARE = 10_000.0
ACRES_PER_HECTARE = 2.47105
MARGIN = 54.0
TITLE_SIZE = 18.0
HEADING_SIZE = 12.0
BODY_SIZE = 9.0
LINE_GAP = 1.4
SECTION_GAP = 14.0
MAP_PANEL_SIZE = 150.0
MAP_PANEL_GAP = 12.0
MAP_MARGIN_RATIO = 0.08
SWATCH_SIZE = 7.0
TABLE_COLUMNS = (0.0, 220.0, 300.0, 370.0)
"""Posición x (desde el margen) de: clase, área, %, estado."""

NO_DATA_NOTICE = (
    "'No data' means a layer does not cover that part of the site. It does not mean there is "
    "no risk."
)
GENERAL_NOTICES = (
    NO_DATA_NOTICE,
    "Areas are computed in EPSG:3310 (California Albers). This report is a screening tool and "
    "does not replace official determinations by the agencies that publish the data.",
)

FIRE_LAYER_IDS = frozenset({"fhsz_sra", "fhsz_lra"})
FIRE_LAYERS_NOTICE = (
    "Why two fire layers? CAL FIRE maps fire hazard separately for the State Responsibility Area "
    "(SRA), where the state is responsible for wildfire protection, and for the Local "
    "Responsibility Area (LRA), where a city or the county is. They cover different land, not "
    "different years: each part of a site falls in one or the other, so the layer that does not "
    "apply shows 'No data'. Federal land is in neither."
)
"""Se imprime cuando el reporte tiene las dos capas de `FIRE_LAYER_IDS`."""

NO_DATA_COLOR: Color = (0.93, 0.93, 0.93)
CLASS_COLORS: dict[str, Color] = {
    "Moderate": (0.95, 0.82, 0.29),
    "High": (0.95, 0.55, 0.16),
    "Very High": (0.70, 0.09, 0.17),
    "NonWildland": (0.75, 0.75, 0.75),
    "A": (0.30, 0.55, 0.85),
    "AE": (0.15, 0.40, 0.75),
    "AH": (0.40, 0.65, 0.90),
    "AO": (0.55, 0.75, 0.95),
    "X": (0.80, 0.90, 0.98),
    "D": (0.82, 0.80, 0.74),
    NO_DATA_CLASS: NO_DATA_COLOR,
}
FALLBACK_COLORS: tuple[Color, ...] = ((0.45, 0.65, 0.45), (0.60, 0.45, 0.70), (0.85, 0.65, 0.50))


@dataclass(frozen=True)
class SiteReport:
    """Un terreno dentro de un reporte: su nombre y su resultado."""

    site_name: str
    result: SiteCheckResult


def build_report(result: SiteCheckResult, site_name: str, generated_at: datetime) -> bytes:
    """Genera el PDF del análisis de un terreno.

    Args:
        result: Resultado de `analyze_site`.
        site_name: Nombre del terreno para el encabezado.
        generated_at: Fecha y hora de generación (se muestra en UTC si trae zona).

    Returns:
        El PDF como bytes.
    """
    return build_reports([SiteReport(site_name, result)], generated_at)


def build_reports(sites: Sequence[SiteReport], generated_at: datetime) -> bytes:
    """Genera un solo PDF con varios terrenos; cada uno empieza en una página nueva.

    Args:
        sites: Terrenos a incluir, en orden.
        generated_at: Fecha y hora de generación (se muestra en UTC si trae zona).

    Returns:
        El PDF como bytes.

    Raises:
        ValueError: Si `sites` está vacío.
    """
    if not sites:
        raise ValueError("A report needs at least one site.")
    flow = _Flow(PdfDocument())
    for index, site in enumerate(sites):
        if index:
            flow.new_page()
        _write_site(flow, site, generated_at)
    return flow.document.to_bytes()


def _write_site(flow: "_Flow", site: SiteReport, generated_at: datetime) -> None:
    result = site.result
    _write_header(flow, result, site.site_name, generated_at)
    _write_maps(flow, result)
    _write_table(flow, result_rows(result))
    _write_sources(flow, _documented_layers(result))
    _write_notices(flow, _documented_layers(result))


def _documented_layers(result: SiteCheckResult) -> tuple[LayerResult, ...]:
    """Capas cuya fuente y avisos van en el reporte: las de riesgo y la de ciudades."""
    return result.layers if result.city is None else (*result.layers, result.city)


class _Flow:
    """Cursor vertical que pasa a una página nueva cuando no queda espacio."""

    def __init__(self, document: PdfDocument) -> None:
        self.document = document
        self.width = document.page_size[0] - 2 * MARGIN
        self.y = document.page_size[1] - MARGIN

    @property
    def page(self) -> PdfPage:
        return self.document.current_page

    def new_page(self) -> None:
        """Pasa a una página nueva y pone el cursor arriba."""
        self.document.new_page()
        self.y = self.document.page_size[1] - MARGIN

    def reserve(self, height: float) -> float:
        """Asegura `height` puntos libres y devuelve la y superior disponible."""
        if self.y - height < MARGIN:
            self.new_page()
        top = self.y
        self.y -= height
        return top

    def text_line(self, text: str, size: float = BODY_SIZE, bold: bool = False) -> None:
        top = self.reserve(size * LINE_GAP)
        self.page.text(MARGIN, top - size, text, size=size, bold=bold)

    def paragraph(self, text: str, size: float = BODY_SIZE) -> None:
        for line in wrap_text(text, self.width, size):
            self.text_line(line, size)

    def heading(self, text: str) -> None:
        self.y -= SECTION_GAP
        self.text_line(text, HEADING_SIZE, bold=True)


def wrap_text(text: str, width: float, size: float) -> list[str]:
    """Corta un texto en líneas que caben en `width` puntos (corta palabras muy largas)."""
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if estimate_text_width(candidate, size) <= width:
            current = candidate
            continue
        if current:
            lines.append(current)
        current = word
        while estimate_text_width(current, size) > width:
            cut = _fitting_prefix_length(current, width, size)
            lines.append(current[:cut])
            current = current[cut:]
    return [*lines, current] if current else lines


def _fitting_prefix_length(word: str, width: float, size: float) -> int:
    length = len(word)
    while length > 1 and estimate_text_width(word[:length], size) > width:
        length -= 1
    return length


def _write_header(
    flow: _Flow, result: SiteCheckResult, site_name: str, generated_at: datetime
) -> None:
    hectares = result.site_area_m2 / M2_PER_HECTARE
    flow.text_line("Site Check report", TITLE_SIZE, bold=True)
    flow.text_line(site_name, HEADING_SIZE, bold=True)
    flow.text_line(f"Region: {result.region_name}")
    cities = city_line(result.city.shares) if result.city else ""
    if cities:
        flow.text_line(f"City: {cities}")
    flow.text_line(f"Site area: {hectares:,.2f} ha ({hectares * ACRES_PER_HECTARE:,.2f} acres)")
    flow.text_line(f"Generated: {_format_datetime(generated_at)}")


def city_line(shares: Sequence[ClassShare]) -> str:
    """Las ciudades del terreno para el reporte, p. ej. "Fontana (80.0%), Rialto (20.0%)".

    Omite las de menos de `MIN_CITY_SHARE_PCT`; con una sola, va sin porcentaje.

    Args:
        shares: Clases de la capa de ciudades, de mayor a menor porcentaje.

    Returns:
        El texto, o "" si ninguna ciudad llega al mínimo.
    """
    named = [share for share in shares if share.pct >= MIN_CITY_SHARE_PCT]
    if len(named) == 1:
        return named[0].hazard_class
    return ", ".join(f"{share.hazard_class} ({share.pct:.1f}%)" for share in named)


def _format_datetime(moment: datetime) -> str:
    suffix = " UTC" if moment.utcoffset() is not None and not moment.utcoffset() else ""
    return f"{moment:%Y-%m-%d %H:%M}{suffix}"


def _write_maps(flow: _Flow, result: SiteCheckResult) -> None:
    flow.heading("Map")
    panels_per_row = max(1, int((flow.width + MAP_PANEL_GAP) // (MAP_PANEL_SIZE + MAP_PANEL_GAP)))
    for start in range(0, len(result.layers), panels_per_row):
        row = result.layers[start : start + panels_per_row]
        legend_height = (1 + max(len(layer.shares) for layer in row)) * BODY_SIZE * LINE_GAP
        top = flow.reserve(MAP_PANEL_SIZE + legend_height + 2 * BODY_SIZE * LINE_GAP)
        for index, layer in enumerate(row):
            left = MARGIN + index * (MAP_PANEL_SIZE + MAP_PANEL_GAP)
            _draw_panel(flow.page, Box(left, top, MAP_PANEL_SIZE, MAP_PANEL_SIZE), result, layer)


def _draw_panel(page: PdfPage, frame: Box, result: SiteCheckResult, layer: LayerResult) -> None:
    title_lines = wrap_text(layer.layer.title, frame.width, BODY_SIZE - 1)[:2]
    for number, line in enumerate(title_lines):
        page.text(frame.x, frame.y - (number + 1) * BODY_SIZE, line, size=BODY_SIZE - 1, bold=True)
    box = Box(frame.x, frame.y - 2.5 * BODY_SIZE - frame.height, frame.width, frame.height)
    page.rect(box, fill=NO_DATA_COLOR, stroke=BLACK)
    to_page = _fit_transform(result.site_geometry, box)
    for index, share in enumerate(layer.shares):
        page.polygon(_rings(share.geometry, to_page), fill=class_color(share.hazard_class, index))
    page.polygon(_rings(result.site_geometry, to_page), stroke=BLACK, line_width=1.2)
    _draw_legend(page, box, layer)


def _draw_legend(page: PdfPage, box: Box, layer: LayerResult) -> None:
    entries = [(share.hazard_class, share.pct) for share in layer.shares]
    if has_no_data(layer):
        entries.append((NO_DATA_CLASS, layer.no_data_pct))
    y = box.y - BODY_SIZE * LINE_GAP
    for index, (hazard_class, pct) in enumerate(entries):
        swatch = Box(box.x, y, SWATCH_SIZE, SWATCH_SIZE)
        page.rect(swatch, fill=class_color(hazard_class, index), stroke=BLACK)
        page.text(box.x + SWATCH_SIZE + 4, y + 1, f"{hazard_class}: {pct:.2f}%", size=BODY_SIZE - 1)
        y -= BODY_SIZE * LINE_GAP


def class_color(hazard_class: str, index: int) -> Color:
    """Color fijo de una clase conocida, o uno de reserva según su posición."""
    return CLASS_COLORS.get(hazard_class, FALLBACK_COLORS[index % len(FALLBACK_COLORS)])


@dataclass(frozen=True)
class _Transform:
    """Escala y traslación de coordenadas métricas a puntos de página."""

    scale: float
    offset_x: float
    offset_y: float

    def apply(self, x: float, y: float) -> tuple[float, float]:
        return (x * self.scale + self.offset_x, y * self.scale + self.offset_y)


def _fit_transform(geometry: BaseGeometry, box: Box) -> _Transform:
    min_x, min_y, max_x, max_y = geometry.bounds
    span = max(max_x - min_x, max_y - min_y) * (1 + 2 * MAP_MARGIN_RATIO) or 1.0
    scale = min(box.width, box.height) / span
    center_x, center_y = (min_x + max_x) / 2, (min_y + max_y) / 2
    return _Transform(
        scale=scale,
        offset_x=box.x + box.width / 2 - center_x * scale,
        offset_y=box.y + box.height / 2 - center_y * scale,
    )


def _rings(geometry: BaseGeometry, transform: _Transform) -> list[list[tuple[float, float]]]:
    parts = list(geometry.geoms) if isinstance(geometry, MultiPolygon) else [geometry]
    return [
        [transform.apply(x, y) for x, y in ring.coords]
        for part in parts
        if isinstance(part, Polygon) and not part.is_empty
        for ring in (part.exterior, *part.interiors)
    ]


def _write_table(flow: _Flow, rows: Sequence[ResultRow]) -> None:
    flow.heading("Results")
    current_layer = None
    for row in rows:
        if row.layer_id != current_layer:
            current_layer = row.layer_id
            flow.y -= BODY_SIZE / 2
            flow.text_line(row.layer_title, bold=True)
            _table_cells(flow, ("Class", "Area (ha)", "% of site", "Status"), bold=True)
        area = f"{row.area_m2 / M2_PER_HECTARE:,.2f}"
        status = "" if row.hazard_class == NO_DATA_CLASS else row.status
        _table_cells(flow, (row.hazard_class, area, f"{row.pct:.2f}%", status))


def _table_cells(flow: _Flow, cells: Sequence[str], bold: bool = False) -> None:
    top = flow.reserve(BODY_SIZE * LINE_GAP)
    for column, cell in zip(TABLE_COLUMNS, cells, strict=True):
        flow.page.text(MARGIN + column, top - BODY_SIZE, cell, size=BODY_SIZE, bold=bold)


def _write_sources(flow: _Flow, layers: Sequence[LayerResult]) -> None:
    flow.heading("Data sources")
    for result in layers:
        layer = result.layer
        flow.text_line(layer.title, bold=True)
        flow.paragraph(
            f"{layer.publisher}. Status: {layer.status}. "
            f"Downloaded: {layer.downloaded_at:%Y-%m-%d}. Source: {layer.source_url}"
        )


def _write_notices(flow: _Flow, layers: Sequence[LayerResult]) -> None:
    flow.heading("Notices")
    notes = [f"{result.layer.title}: {result.layer.notes}" for result in layers]
    layer_ids = {result.layer.layer_id for result in layers}
    fire = (FIRE_LAYERS_NOTICE,) if FIRE_LAYER_IDS.issubset(layer_ids) else ()
    for notice in (*GENERAL_NOTICES, *fire, *dict.fromkeys(notes)):
        flow.paragraph(f"- {notice}")
