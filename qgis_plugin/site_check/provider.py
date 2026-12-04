"""Proveedor de Processing "Site Check"."""

from qgis.core import QgsProcessingProvider

from site_check.algorithm import SiteCheckAlgorithm

PROVIDER_ID = "sitecheck"


class SiteCheckProvider(QgsProcessingProvider):
    """Agrupa los algoritmos de Site Check en la caja de herramientas."""

    def id(self) -> str:
        """Identificador usado en `qgis_process run sitecheck:...`."""
        return PROVIDER_ID

    def name(self) -> str:
        """Nombre visible en la caja de herramientas."""
        return "Site Check"

    def loadAlgorithms(self) -> None:  # noqa: N802 (nombre exigido por QGIS)
        """Registra los algoritmos del proveedor."""
        self.addAlgorithm(SiteCheckAlgorithm())
