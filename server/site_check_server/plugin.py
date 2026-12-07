"""Registro del servicio SITECHECK en QGIS Server."""

import logging
from typing import Any

from site_check_core.settings import reference_data_dir
from site_check_server.service import SiteCheckService

_LOG = logging.getLogger(__name__)


class SiteCheckServerPlugin:
    """Plugin de servidor: crea el servicio y lo registra al arrancar."""

    def __init__(self, server_iface: Any) -> None:
        """Registra el servicio en el registro de servicios de QGIS Server.

        Args:
            server_iface: `QgsServerInterface` que QGIS Server pasa al plugin.
        """
        folder = reference_data_dir()
        self._service = SiteCheckService(folder, server_iface)
        server_iface.serviceRegistry().registerService(self._service)
        _LOG.info("Site Check service registered; reference data in %s", folder)
