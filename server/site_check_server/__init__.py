"""Plugin de QGIS Server de Site Check: registra el servicio SITECHECK.

La carpeta de datos de referencia sale de `SITE_CHECK_REFERENCE_DIR`
(ver `site_check_core.settings.reference_data_dir`).
"""

from typing import Any


def serverClassFactory(server_iface: Any) -> Any:  # noqa: N802 (nombre exigido por QGIS)
    """Punto de entrada que QGIS Server llama al cargar el plugin."""
    from site_check_server.plugin import SiteCheckServerPlugin  # noqa: PLC0415 (requiere QGIS)

    return SiteCheckServerPlugin(server_iface)
