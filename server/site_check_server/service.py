"""Servicio SITECHECK de QGIS Server: traduce entre QGIS y `handler`.

Uso: `POST /ows/?SERVICE=SITECHECK&REQUEST=Analyze` (JSON) o `REQUEST=Report`
(PDF, con `NAME` opcional), con el polígono en GeoJSON como cuerpo. Las capas
de referencia viven en el servidor; no hace falta `MAP`.
"""

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from qgis.PyQt.QtCore import QByteArray
from qgis.server import QgsServerRequest, QgsService

from site_check_core.errors import SiteCheckError
from site_check_server.handler import (
    ReferenceData,
    ServiceResponse,
    SiteCheckRequest,
    handle_request,
    internal_error_response,
    load_reference_data,
    unavailable_response,
)

SERVICE_NAME = "SITECHECK"
SERVICE_VERSION = "1.0.0"
_LOG = logging.getLogger(__name__)


class SiteCheckService(QgsService):
    """Servicio de QGIS Server que analiza un terreno con `site_check_core`."""

    def __init__(self, reference_dir: Path, server_iface: Any) -> None:
        """Crea el servicio; las capas se cargan en la primera petición.

        Args:
            reference_dir: Carpeta con `manifest.json` y los GeoPackage.
            server_iface: `QgsServerInterface`, para leer el cuerpo del POST.
        """
        super().__init__()
        self._reference_dir = reference_dir
        self._server_iface = server_iface
        self._data: ReferenceData | None = None

    def name(self) -> str:
        """Valor de `SERVICE` que atiende este servicio."""
        return SERVICE_NAME

    def version(self) -> str:
        """Versión del servicio."""
        return SERVICE_VERSION

    def allowMethod(self, method: Any) -> bool:  # noqa: N802 (nombre exigido por QGIS)
        """Solo acepta POST: el polígono va en el cuerpo."""
        return bool(method == QgsServerRequest.Method.PostMethod)

    def executeRequest(self, request: Any, response: Any, project: Any) -> None:  # noqa: N802
        """Atiende la petición y escribe código, tipo y cuerpo de la respuesta.

        Nunca deja escapar una excepción: QGIS Server se queda colgado si eso pasa.
        """
        try:
            reply = self._reply(request)
        except Exception:  # noqa: BLE001 (última red: el error se registra y se responde 500)
            _LOG.exception("Unexpected error in the SITECHECK service")
            reply = internal_error_response()
        response.setStatusCode(reply.status)
        response.setHeader("Content-Type", reply.content_type)
        response.write(QByteArray(reply.body))

    def _reply(self, request: Any) -> ServiceResponse:
        site_request = SiteCheckRequest(
            name=request.parameter("REQUEST"),
            body=self._post_body(),
            site_name=request.parameter("NAME"),
        )
        try:
            data = self._reference_data()
        except SiteCheckError as error:
            _LOG.error("Reference data unavailable: %s", error)
            return unavailable_response(error)
        return handle_request(site_request, data, datetime.now(UTC))

    def _post_body(self) -> bytes:
        # El `request` que llega a un servicio en Python es una copia de la clase
        # base: pierde el cuerpo de FastCGI y `request.data()` viene vacío. El
        # manejador de la petición conserva el original.
        return bytes(self._server_iface.requestHandler().data())

    def _reference_data(self) -> ReferenceData:
        if self._data is None:
            self._data = load_reference_data(self._reference_dir)
        return self._data
