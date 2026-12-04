"""Escritor de PDF mínimo, sin dependencias.

Cubre lo que necesita el reporte: páginas tamaño carta, texto en Helvetica
(codificación WinAnsi, que incluye los acentos del español), líneas,
rectángulos y polígonos con huecos. Se escribió porque QGIS 4 no incluye
ninguna biblioteca de PDF (reportlab y fpdf2 requieren Pillow), y así el
reporte sale idéntico en QGIS, el servidor y la web.
"""

from collections.abc import Sequence
from dataclasses import dataclass

Color = tuple[float, float, float]
Point = tuple[float, float]

BLACK: Color = (0.0, 0.0, 0.0)
GRAY: Color = (0.5, 0.5, 0.5)
LETTER_SIZE: Point = (612.0, 792.0)
"""Tamaño carta en puntos (1/72 de pulgada)."""

MIN_RING_POINTS = 3
"""Un anillo necesita al menos 3 vértices para encerrar área."""

_TEXT_ENCODING = "cp1252"
_FONT_REGULAR = "F1"
_FONT_BOLD = "F2"
_NARROW_CHARS = frozenset("iljtf.,;:'!|()[] ")
_WIDE_CHARS = frozenset("mwMW@%")
_NARROW_EM = 0.28
_WIDE_EM = 0.85
_UPPER_EM = 0.67
_DEFAULT_EM = 0.53
_XREF_ENTRY = "{offset:010d} 00000 n \n"


@dataclass(frozen=True)
class Box:
    """Rectángulo con esquina inferior izquierda en (x, y), en puntos."""

    x: float
    y: float
    width: float
    height: float


def estimate_text_width(text: str, size: float) -> float:
    """Estima el ancho en puntos de un texto en Helvetica (para cortar líneas)."""
    return size * sum(_char_em(char) for char in text)


def _char_em(char: str) -> float:
    if char in _NARROW_CHARS:
        return _NARROW_EM
    if char in _WIDE_CHARS:
        return _WIDE_EM
    return _UPPER_EM if char.isupper() else _DEFAULT_EM


class PdfPage:
    """Una página: acumula operadores de dibujo del flujo de contenido."""

    def __init__(self) -> None:
        """Crea una página vacía."""
        self._operators: list[str] = []

    def text(self, x: float, y: float, text: str, *, size: float = 10, bold: bool = False) -> None:
        """Escribe `text` con la línea base en (x, y)."""
        font = _FONT_BOLD if bold else _FONT_REGULAR
        self._operators.append(
            f"0 g BT /{font} {_num(size)} Tf {_num(x)} {_num(y)} Td ({_escape(text)}) Tj ET"
        )

    def line(self, start: Point, end: Point, *, width: float = 0.5, color: Color = GRAY) -> None:
        """Traza una línea recta de `start` a `end`."""
        (x1, y1), (x2, y2) = start, end
        self._operators.append(
            f"{_rgb(color, stroke=True)} {_num(width)} w "
            f"{_num(x1)} {_num(y1)} m {_num(x2)} {_num(y2)} l S"
        )

    def rect(self, box: Box, *, fill: Color | None = None, stroke: Color | None = None) -> None:
        """Dibuja un rectángulo."""
        path = f"{_num(box.x)} {_num(box.y)} {_num(box.width)} {_num(box.height)} re"
        self._operators.append(f"{_paint_setup(fill, stroke, 0.5)} {path} {_paint(fill, stroke)}")

    def polygon(
        self,
        rings: Sequence[Sequence[Point]],
        fill: Color | None = None,
        stroke: Color | None = None,
        line_width: float = 0.5,
    ) -> None:
        """Dibuja un polígono; los anillos interiores son huecos (regla par-impar)."""
        path = " ".join(_ring_path(ring) for ring in rings if len(ring) >= MIN_RING_POINTS)
        if path:
            operator = _paint(fill, stroke, even_odd=True)
            self._operators.append(f"{_paint_setup(fill, stroke, line_width)} {path} {operator}")

    def content(self) -> str:
        """Devuelve el flujo de contenido de la página."""
        return "\n".join(self._operators)


class PdfDocument:
    """Documento con una o más páginas del mismo tamaño."""

    def __init__(self, page_size: Point = LETTER_SIZE) -> None:
        """Crea un documento con una página vacía."""
        self.page_size = page_size
        self._pages: list[PdfPage] = [PdfPage()]

    @property
    def current_page(self) -> PdfPage:
        """La última página agregada."""
        return self._pages[-1]

    def new_page(self) -> PdfPage:
        """Agrega una página vacía y la devuelve."""
        self._pages.append(PdfPage())
        return self.current_page

    def to_bytes(self) -> bytes:
        """Serializa el documento como PDF 1.4."""
        return _serialize(_objects(self._pages, self.page_size))


def _objects(pages: Sequence[PdfPage], page_size: Point) -> list[bytes]:
    first_page = 5
    kids = " ".join(f"{first_page + 2 * index} 0 R" for index in range(len(pages)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(),
        _font("Helvetica"),
        _font("Helvetica-Bold"),
    ]
    media_box = f"[0 0 {_num(page_size[0])} {_num(page_size[1])}]"
    for index, page in enumerate(pages):
        content_ref = first_page + 2 * index + 1
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox {media_box} "
            f"/Resources << /Font << /{_FONT_REGULAR} 3 0 R /{_FONT_BOLD} 4 0 R >> >> "
            f"/Contents {content_ref} 0 R >>".encode()
        )
        objects.append(_stream(page.content().encode(_TEXT_ENCODING)))
    return objects


def _serialize(objects: Sequence[bytes]) -> bytes:
    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_offset = len(output)
    output += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    output += "".join(_XREF_ENTRY.format(offset=offset) for offset in offsets).encode()
    output += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n"
    ).encode()
    return bytes(output)


def _font(name: str) -> bytes:
    return (
        f"<< /Type /Font /Subtype /Type1 /BaseFont /{name} /Encoding /WinAnsiEncoding >>".encode()
    )


def _stream(data: bytes) -> bytes:
    return f"<< /Length {len(data)} >>\nstream\n".encode() + data + b"\nendstream"


def _escape(text: str) -> str:
    safe = text.encode(_TEXT_ENCODING, errors="replace").decode(_TEXT_ENCODING)
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _ring_path(ring: Sequence[Point]) -> str:
    start, *rest = ring
    segments = " ".join(f"{_num(x)} {_num(y)} l" for x, y in rest)
    return f"{_num(start[0])} {_num(start[1])} m {segments} h"


def _paint_setup(fill: Color | None, stroke: Color | None, line_width: float) -> str:
    parts = [_rgb(fill, stroke=False)] if fill else []
    if stroke:
        parts += [_rgb(stroke, stroke=True), f"{_num(line_width)} w"]
    return " ".join(parts)


def _paint(fill: Color | None, stroke: Color | None, even_odd: bool = False) -> str:
    suffix = "*" if even_odd else ""
    if fill and stroke:
        return f"B{suffix}"
    if fill:
        return f"f{suffix}"
    return "S" if stroke else "n"


def _rgb(color: Color | None, stroke: bool) -> str:
    red, green, blue = color or BLACK
    return f"{_num(red)} {_num(green)} {_num(blue)} {'RG' if stroke else 'rg'}"


def _num(value: float) -> str:
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text
