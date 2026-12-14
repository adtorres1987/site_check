"""Configuración central de Site Check.

Los valores fijos del dominio (CRS, región) son constantes con nombre. Las rutas
se pueden sobrescribir con variables de entorno para que cada interfaz (QGIS,
Docker, CI) apunte a sus propios datos sin tocar el código.
"""

import math
import os
from dataclasses import dataclass
from pathlib import Path

AREA_CRS = "EPSG:3310"
"""CRS para calcular áreas: California Albers (metros, igual área)."""

WEB_CRS = "EPSG:4326"
"""CRS de entrada y salida para la web (WGS 84)."""

AREA_TOLERANCE_PCT = 1.0
"""Diferencia máxima aceptada (puntos porcentuales) contra un cálculo de referencia."""

REGION_OUTSIDE_TOLERANCE_PCT = 1.0
"""% máximo del terreno que puede quedar fuera de la región (diferencias de digitalización)."""

M2_PER_KM2 = 1_000_000.0

MIN_CITY_SHARE_PCT = 1.0
"""% mínimo del terreno para nombrar una ciudad: lo menor suele ser desalineación de los datos."""

MAX_BODY_BYTES = 5 * 1024 * 1024
"""Tamaño máximo del cuerpo de una petición (5 MiB): sobra para el polígono de un terreno."""

DEFAULT_MAX_SITE_AREA_KM2 = 50.0
"""Área máxima de un terreno (50 km², unas 12,350 acres): cubre proyectos solares grandes."""

MAX_SITE_AREA_ENV = "SITE_CHECK_MAX_SITE_AREA_KM2"
"""Variable de entorno que sobrescribe el área máxima, en km²."""

DEFAULT_MIN_SITE_AREA_M2 = 1.0
"""Área mínima de un terreno: menos es un polígono degenerado o con el CRS equivocado."""

MIN_SITE_AREA_ENV = "SITE_CHECK_MIN_SITE_AREA_M2"
"""Variable de entorno que sobrescribe el área mínima, en m²."""

REFERENCE_DATA_DIR_ENV = "SITE_CHECK_REFERENCE_DIR"
"""Variable de entorno que sobrescribe la carpeta de capas de referencia."""

_REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Region:
    """Región que cubre el análisis.

    Attributes:
        name: Nombre legible, usado en reportes y mensajes de error.
        state_fips: Código FIPS del estado.
        county_geoid: GEOID del condado según el Census (estado + condado).
        county_name: Nombre del condado como lo escribe CDTFA en sus límites de ciudades.
    """

    name: str
    state_fips: str
    county_geoid: str
    county_name: str


REGION = Region(
    name="San Bernardino County, CA",
    state_fips="06",
    county_geoid="06071",
    county_name="San Bernardino County",
)


def reference_data_dir() -> Path:
    """Devuelve la carpeta donde viven los GeoPackage de referencia.

    Returns:
        La ruta de `SITE_CHECK_REFERENCE_DIR` si está definida; si no,
        `data/reference/` dentro del repositorio.
    """
    override = os.environ.get(REFERENCE_DATA_DIR_ENV)
    if override:
        return Path(override)
    return _REPO_ROOT / "data" / "reference"


def max_site_area_m2() -> float:
    """Devuelve el área máxima de un terreno, en m².

    Returns:
        `SITE_CHECK_MAX_SITE_AREA_KM2` (en km²) si está definida; si no,
        `DEFAULT_MAX_SITE_AREA_KM2`.

    Raises:
        ValueError: Si la variable no es un número finito mayor que cero.
    """
    return _positive_env(MAX_SITE_AREA_ENV, DEFAULT_MAX_SITE_AREA_KM2) * M2_PER_KM2


def min_site_area_m2() -> float:
    """Devuelve el área mínima de un terreno, en m².

    Returns:
        `SITE_CHECK_MIN_SITE_AREA_M2` si está definida; si no, `DEFAULT_MIN_SITE_AREA_M2`.

    Raises:
        ValueError: Si la variable no es un número finito mayor que cero.
    """
    return _positive_env(MIN_SITE_AREA_ENV, DEFAULT_MIN_SITE_AREA_M2)


def _positive_env(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        value = math.nan
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive number, got '{raw}'")
    return value
