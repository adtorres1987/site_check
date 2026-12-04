"""Ciclo de vida del plugin: agrega y quita el proveedor de Processing."""

from qgis.core import QgsApplication

from site_check.provider import SiteCheckProvider


class SiteCheckPlugin:
    """Plugin sin interfaz propia: todo se usa desde la caja de herramientas de Processing."""

    def __init__(self) -> None:
        """Crea el plugin sin registrar nada todavía."""
        self._provider: SiteCheckProvider | None = None

    def initProcessing(self) -> None:  # noqa: N802 (nombre exigido por QGIS)
        """Registra el proveedor; QGIS lo llama también desde `qgis_process`."""
        self._provider = SiteCheckProvider()
        QgsApplication.processingRegistry().addProvider(self._provider)

    def initGui(self) -> None:  # noqa: N802 (nombre exigido por QGIS)
        """Inicializa el plugin en QGIS Desktop."""
        self.initProcessing()

    def unload(self) -> None:
        """Quita el proveedor al desactivar el plugin."""
        if self._provider is not None:
            QgsApplication.processingRegistry().removeProvider(self._provider)
            self._provider = None
