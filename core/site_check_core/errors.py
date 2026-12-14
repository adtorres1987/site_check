"""Excepciones de dominio de Site Check.

Todas heredan de `SiteCheckError`, para que las interfaces (QGIS, servidor, web)
puedan capturar los errores del núcleo con un solo `except` y traducirlos a su
propio formato (mensaje en QGIS, código HTTP, etc.).
"""

from site_check_core.settings import M2_PER_KM2


class SiteCheckError(Exception):
    """Base de todos los errores de dominio del núcleo."""


class InvalidGeometryError(SiteCheckError):
    """La geometría de entrada es inválida y no se pudo reparar.

    Attributes:
        reason: Explicación legible del problema (p. ej. la auto-intersección).
    """

    def __init__(self, reason: str) -> None:
        """Crea el error.

        Args:
            reason: Explicación legible de por qué la geometría es inválida.
        """
        super().__init__(f"Invalid geometry: {reason}")
        self.reason = reason


class OutOfRegionError(SiteCheckError):
    """La geometría de entrada queda fuera de la región soportada.

    Attributes:
        region_name: Nombre de la región que cubre el análisis.
    """

    def __init__(self, region_name: str) -> None:
        """Crea el error.

        Args:
            region_name: Nombre de la región soportada (p. ej. el condado).
        """
        super().__init__(f"Geometry is outside the supported region: {region_name}")
        self.region_name = region_name


class LayerUnavailableError(SiteCheckError):
    """Una capa de referencia no se pudo abrir o leer.

    Attributes:
        layer_id: Identificador de la capa en el manifiesto.
        cause: Descripción de la causa (archivo ausente, error de lectura...).
    """

    def __init__(self, layer_id: str, cause: str) -> None:
        """Crea el error.

        Args:
            layer_id: Identificador de la capa en el manifiesto.
            cause: Descripción de la causa del fallo.
        """
        super().__init__(f"Reference layer '{layer_id}' is unavailable: {cause}")
        self.layer_id = layer_id
        self.cause = cause


class SiteTooLargeError(SiteCheckError):
    """El terreno supera el área máxima que se analiza.

    Attributes:
        area_m2: Área del terreno en m².
        max_area_m2: Área máxima permitida en m².
    """

    def __init__(self, area_m2: float, max_area_m2: float) -> None:
        """Crea el error.

        Args:
            area_m2: Área del terreno en m².
            max_area_m2: Área máxima permitida en m².
        """
        super().__init__(
            f"The site is {area_m2 / M2_PER_KM2:.1f} km², "
            f"larger than the {max_area_m2 / M2_PER_KM2:g} km² maximum"
        )
        self.area_m2 = area_m2
        self.max_area_m2 = max_area_m2


class SiteTooSmallError(SiteCheckError):
    """El terreno es menor que el área mínima (polígono degenerado o CRS equivocado).

    Attributes:
        area_m2: Área del terreno en m².
        min_area_m2: Área mínima permitida en m².
    """

    def __init__(self, area_m2: float, min_area_m2: float) -> None:
        """Crea el error.

        Args:
            area_m2: Área del terreno en m².
            min_area_m2: Área mínima permitida en m².
        """
        super().__init__(
            f"The site is {_format_m2(area_m2)} m², "
            f"smaller than the {_format_m2(min_area_m2)} m² minimum"
        )
        self.area_m2 = area_m2
        self.min_area_m2 = min_area_m2


def _format_m2(area_m2: float) -> str:
    # 160004.7 -> "160,005"; 0.000123 -> "0.00012".
    return f"{area_m2:,.0f}" if area_m2 >= 1 else f"{area_m2:.2g}"
