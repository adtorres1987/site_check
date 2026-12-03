"""Calcula el resultado esperado de los polígonos de prueba.

Uso:
    python scripts/compute_expected.py

Lee cada caso de `TEST_CASES`, cruza su polígono con las capas de
`data/reference/` y escribe `data/test_polygons/expected.json`.

Este cálculo es **independiente** de `site_check_core` (usa GeoPandas
directamente): sirve como referencia para validar el núcleo en la Fase 1. Los
valores deben revisarse a mano en QGIS antes de cerrar la Fase 0.
"""

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import geopandas as gpd
from shapely import union_all
from shapely.geometry.base import BaseGeometry

from site_check_core.settings import AREA_CRS, reference_data_dir

logger = logging.getLogger("compute_expected")

TEST_POLYGONS_DIR = Path(__file__).resolve().parents[1] / "data" / "test_polygons"
EXPECTED_FILE_NAME = "expected.json"
PCT_DECIMALS = 2
FULL_PCT = 100.0
AREA_TOLERANCE_PCT = 1.0

CLASS_FIELDS: dict[str, str] = {
    "fhsz_sra": "FHSZ_Description",
    "fhsz_lra": "FHSZ_Description",
    "nfhl_flood_zones": "FLD_ZONE",
}
"""Campo que define la clase de cada capa de riesgo."""


@dataclass(frozen=True)
class TestCase:
    """Un polígono de prueba y lo que se espera de él."""

    file_name: str
    description: str
    expected_error: str | None = None


TEST_CASES: tuple[TestCase, ...] = (
    TestCase("inside_very_high.geojson", "Totalmente dentro de una zona Very High (SRA)."),
    TestCase("outside_all_layers.geojson", "Fuera de todas las capas de riesgo."),
    TestCase("border_high_very_high.geojson", "Cruza el borde High / Very High (aprox. 50/50)."),
    TestCase(
        "inside_very_high_epsg2229.geojson",
        "El mismo polígono que inside_very_high, en EPSG:2229 (State Plane V, pies).",
    ),
    TestCase(
        "invalid_self_intersection.geojson",
        "Moño (bowtie) con auto-intersección: debe dar un error controlado.",
        expected_error="InvalidGeometryError",
    ),
)


def area_pct_by_class(
    polygon: BaseGeometry, layer: gpd.GeoDataFrame, class_field: str
) -> dict[str, float]:
    """Porcentaje del polígono cubierto por cada clase de la capa.

    Las entidades de una misma clase se unen antes de medir, para no contar
    dos veces las zonas que se solapan.

    Args:
        polygon: Polígono en el mismo CRS (métrico) que la capa.
        layer: Capa de riesgo.
        class_field: Campo con la clase (p. ej. `FLD_ZONE`).

    Returns:
        Clase → % del área del polígono, redondeado; solo clases con área > 0.
    """
    candidates = layer[layer.intersects(polygon)]
    result: dict[str, float] = {}
    for zone, group in candidates.groupby(class_field):
        covered = union_all(group.geometry.intersection(polygon).to_numpy()).area
        if covered > 0:
            result[str(zone)] = round(FULL_PCT * covered / polygon.area, PCT_DECIMALS)
    return result


def load_polygon(path: Path) -> BaseGeometry:
    """Lee un GeoJSON de un solo polígono y lo devuelve en `AREA_CRS`."""
    frame = gpd.read_file(path).to_crs(AREA_CRS)
    geometry: BaseGeometry = frame.geometry.iloc[0]
    return geometry


def expected_for_case(case: TestCase, layers: dict[str, gpd.GeoDataFrame]) -> dict[str, Any]:
    """Arma la entrada de `expected.json` para un caso."""
    entry: dict[str, Any] = {"description": case.description}
    if case.expected_error:
        entry["expected_error"] = case.expected_error
        return entry
    polygon = load_polygon(TEST_POLYGONS_DIR / case.file_name)
    entry["area_m2"] = round(polygon.area, PCT_DECIMALS)
    entry["tolerance_pct"] = AREA_TOLERANCE_PCT
    entry["layers"] = {
        layer_id: area_pct_by_class(polygon, layer, CLASS_FIELDS[layer_id])
        for layer_id, layer in layers.items()
    }
    return entry


def load_layers(reference_dir: Path) -> dict[str, gpd.GeoDataFrame]:
    """Carga las capas de riesgo de `reference_dir` en `AREA_CRS`."""
    return {
        layer_id: gpd.read_file(reference_dir / f"{layer_id}.gpkg").to_crs(AREA_CRS)
        for layer_id in CLASS_FIELDS
    }


def main() -> None:
    """Calcula todos los casos y escribe `expected.json`."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    layers = load_layers(reference_data_dir())
    expected = {case.file_name: expected_for_case(case, layers) for case in TEST_CASES}
    path = TEST_POLYGONS_DIR / EXPECTED_FILE_NAME
    path.write_text(json.dumps(expected, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    logger.info("Expected results written to %s", path)


if __name__ == "__main__":
    main()
