"""Registration of the SITECHECK service in QGIS Server."""

import logging
from typing import Any

from site_check_core.settings import reference_data_dir
from site_check_server.service import SiteCheckService

_LOG = logging.getLogger(__name__)


class SiteCheckServerPlugin:
    """Server plugin: it creates the service and registers it at startup."""

    def __init__(self, server_iface: Any) -> None:
        """Register the service in the QGIS Server service registry.

        Args:
            server_iface: `QgsServerInterface` that QGIS Server passes to the plugin.
        """
        folder = reference_data_dir()
        self._service = SiteCheckService(folder, server_iface)
        server_iface.serviceRegistry().registerService(self._service)
        _LOG.info("Site Check service registered; reference data in %s", folder)
