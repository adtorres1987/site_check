"""Processing provider "Site Check"."""

from qgis.core import QgsProcessingProvider

from site_check.algorithm import SiteCheckAlgorithm

PROVIDER_ID = "sitecheck"


class SiteCheckProvider(QgsProcessingProvider):
    """Group the Site Check algorithms in the toolbox."""

    def id(self) -> str:
        """Id used in `qgis_process run sitecheck:...`."""
        return PROVIDER_ID

    def name(self) -> str:
        """Name shown in the toolbox."""
        return "Site Check"

    def loadAlgorithms(self) -> None:  # noqa: N802 (name required by QGIS)
        """Register the provider's algorithms."""
        self.addAlgorithm(SiteCheckAlgorithm())
