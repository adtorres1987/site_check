"""Plugin life cycle: it adds and removes the Processing provider."""

from qgis.core import QgsApplication

from site_check.provider import SiteCheckProvider


class SiteCheckPlugin:
    """Plugin without its own interface: everything is used from the Processing toolbox."""

    def __init__(self) -> None:
        """Create the plugin without registering anything yet."""
        self._provider: SiteCheckProvider | None = None

    def initProcessing(self) -> None:  # noqa: N802 (name required by QGIS)
        """Register the provider; QGIS also calls this from `qgis_process`."""
        self._provider = SiteCheckProvider()
        QgsApplication.processingRegistry().addProvider(self._provider)

    def initGui(self) -> None:  # noqa: N802 (name required by QGIS)
        """Initialize the plugin in QGIS Desktop."""
        self.initProcessing()

    def unload(self) -> None:
        """Remove the provider when the plugin is disabled."""
        if self._provider is not None:
            QgsApplication.processingRegistry().removeProvider(self._provider)
            self._provider = None
