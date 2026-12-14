"""Site Check domain exceptions.

They all inherit from `SiteCheckError`, so the interfaces (QGIS, server, web)
can catch the core's errors with a single `except` and translate them into their
own format (a QGIS message, an HTTP status, etc.).
"""

from site_check_core.settings import M2_PER_KM2


class SiteCheckError(Exception):
    """Base of every core domain error."""


class InvalidGeometryError(SiteCheckError):
    """The input geometry is invalid and could not be repaired.

    Attributes:
        reason: Readable explanation of the problem (e.g. the self-intersection).
    """

    def __init__(self, reason: str) -> None:
        """Create the error.

        Args:
            reason: Readable explanation of why the geometry is invalid.
        """
        super().__init__(f"Invalid geometry: {reason}")
        self.reason = reason


class OutOfRegionError(SiteCheckError):
    """The input geometry is outside the supported region.

    Attributes:
        region_name: Name of the region the analysis covers.
    """

    def __init__(self, region_name: str) -> None:
        """Create the error.

        Args:
            region_name: Name of the supported region (e.g. the county).
        """
        super().__init__(f"Geometry is outside the supported region: {region_name}")
        self.region_name = region_name


class LayerUnavailableError(SiteCheckError):
    """A reference layer could not be opened or read.

    Attributes:
        layer_id: Layer id in the manifest.
        cause: What went wrong (missing file, read error...).
    """

    def __init__(self, layer_id: str, cause: str) -> None:
        """Create the error.

        Args:
            layer_id: Layer id in the manifest.
            cause: What went wrong.
        """
        super().__init__(f"Reference layer '{layer_id}' is unavailable: {cause}")
        self.layer_id = layer_id
        self.cause = cause


class SiteTooLargeError(SiteCheckError):
    """The site is larger than the maximum area that is analyzed.

    Attributes:
        area_m2: Site area in m².
        max_area_m2: Maximum allowed area in m².
    """

    def __init__(self, area_m2: float, max_area_m2: float) -> None:
        """Create the error.

        Args:
            area_m2: Site area in m².
            max_area_m2: Maximum allowed area in m².
        """
        super().__init__(
            f"The site is {area_m2 / M2_PER_KM2:.1f} km², "
            f"larger than the {max_area_m2 / M2_PER_KM2:g} km² maximum"
        )
        self.area_m2 = area_m2
        self.max_area_m2 = max_area_m2


class SiteTooSmallError(SiteCheckError):
    """The site is smaller than the minimum area (degenerate polygon or wrong CRS).

    Attributes:
        area_m2: Site area in m².
        min_area_m2: Minimum allowed area in m².
    """

    def __init__(self, area_m2: float, min_area_m2: float) -> None:
        """Create the error.

        Args:
            area_m2: Site area in m².
            min_area_m2: Minimum allowed area in m².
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
