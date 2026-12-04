import io
import re

import pytest
from pypdf import PdfReader

from site_check_core.pdf import BLACK, Box, PdfDocument, estimate_text_width


def _read(document: PdfDocument) -> PdfReader:
    return PdfReader(io.BytesIO(document.to_bytes()))


def test_empty_document_has_one_blank_page() -> None:
    reader = _read(PdfDocument())

    assert len(reader.pages) == 1


def test_output_is_a_pdf_file() -> None:
    data = PdfDocument().to_bytes()

    assert data.startswith(b"%PDF-1.4")
    assert data.rstrip().endswith(b"%%EOF")


def test_xref_offsets_point_to_their_objects() -> None:
    document = PdfDocument()
    document.current_page.text(50, 700, "Hello")
    data = document.to_bytes()

    xref_start = int(re.findall(rb"startxref\s+(\d+)", data)[-1])
    entries = re.findall(rb"(\d{10}) 00000 n", data[xref_start:])
    for number, offset in enumerate(entries, start=1):
        assert data[int(offset) :].startswith(f"{number} 0 obj".encode())


def test_text_is_extractable() -> None:
    document = PdfDocument()
    document.current_page.text(50, 700, "Fire Hazard: Very High", size=12, bold=True)

    assert "Fire Hazard: Very High" in _read(document).pages[0].extract_text()


def test_parentheses_and_backslashes_are_escaped() -> None:
    document = PdfDocument()
    document.current_page.text(50, 700, r"Zone (SRA) \ 50%")

    assert r"Zone (SRA) \ 50%" in _read(document).pages[0].extract_text()


def test_spanish_accents_are_kept() -> None:
    document = PdfDocument()
    document.current_page.text(50, 700, "Área afectada · Año")

    assert "Área afectada · Año" in _read(document).pages[0].extract_text()


def test_characters_outside_winansi_are_replaced() -> None:
    document = PdfDocument()
    document.current_page.text(50, 700, "Fire 🔥 zone")

    assert "Fire ? zone" in _read(document).pages[0].extract_text()


def test_new_page_adds_a_page() -> None:
    document = PdfDocument()
    document.current_page.text(50, 700, "Page one")
    document.new_page().text(50, 700, "Page two")

    reader = _read(document)

    assert len(reader.pages) == 2
    assert "Page two" in reader.pages[1].extract_text()


def test_shapes_produce_drawing_operators() -> None:
    document = PdfDocument()
    page = document.current_page
    page.line((0, 0), (100, 100), color=BLACK)
    page.rect(Box(10, 10, 50, 20), fill=(1.0, 0.5, 0.0), stroke=BLACK)
    page.polygon([[(0, 0), (10, 0), (10, 10)], [(2, 2), (4, 2), (4, 4)]], fill=(0.0, 0.0, 1.0))

    content = page.content()

    assert "re" in content
    assert "f*" in content or "B*" in content
    assert "1 0.5 0 rg" in content


def test_estimated_width_grows_with_text_and_size() -> None:
    assert estimate_text_width("abc", 10) < estimate_text_width("abcdef", 10)
    assert estimate_text_width("abc", 20) == pytest.approx(2 * estimate_text_width("abc", 10))
