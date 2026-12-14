"""Site Check QGIS Server plugin: it registers the SITECHECK service.

The reference data folder comes from `SITE_CHECK_REFERENCE_DIR`
(see `site_check_core.settings.reference_data_dir`).
"""

from typing import Any


def serverClassFactory(server_iface: Any) -> Any:  # noqa: N802 (name required by QGIS)
    """Entry point that QGIS Server calls when it loads the plugin."""
    from site_check_server.plugin import SiteCheckServerPlugin  # noqa: PLC0415 (requiere QGIS)

    return SiteCheckServerPlugin(server_iface)
