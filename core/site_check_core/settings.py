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

MAX_BODY_BYTES = 5 * 1024 * 1024
"""Tamaño máximo del cuerpo de una petición (5 MiB): sobra para el polígono de un terreno."""

DEFAULT_MAX_SITE_AREA_KM2 = 50.0
"""Área máxima de un terreno (50 km², unas 12,350 acres): cubre proyectos solares grandes."""

MAX_SITE_AREA_ENV = "SITE_CHECK_MAX_SITE_AREA_KM2"
"""Variable de entorno que sobrescribe el área máxima, en km²."""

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
    """

    name: str
    state_fips: str
    county_geoid: str


REGION = Region(name="San Bernardino County, CA", state_fips="06", county_geoid="06071")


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
    raw = os.environ.get(MAX_SITE_AREA_ENV)
    if not raw:
        return DEFAULT_MAX_SITE_AREA_KM2 * M2_PER_KM2
    try:
        km2 = float(raw)
    except ValueError:
        km2 = math.nan
    if not math.isfinite(km2) or km2 <= 0:
        raise ValueError(f"{MAX_SITE_AREA_ENV} must be a positive number of km², got '{raw}'")
    return km2 * M2_PER_KM2
