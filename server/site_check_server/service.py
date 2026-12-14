"""SITECHECK service of QGIS Server: it translates between QGIS and `handler`.

Usage: `POST /ows/?SERVICE=SITECHECK&REQUEST=Analyze` (JSON) or `REQUEST=Report`
(PDF, with an optional `NAME`), with the GeoJSON polygon as the body. The reference
layers live on the server; `MAP` is not needed.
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
    """QGIS Server service that analyzes a site with `site_check_core`."""

    def __init__(self, reference_dir: Path, server_iface: Any) -> None:
        """Create the service; the layers load on the first request.

        Args:
            reference_dir: Folder with `manifest.json` and the GeoPackages.
            server_iface: `QgsServerInterface`, to read the POST body.
        """
        super().__init__()
        self._reference_dir = reference_dir
        self._server_iface = server_iface
        self._data: ReferenceData | None = None

    def name(self) -> str:
        """`SERVICE` value this service handles."""
        return SERVICE_NAME

    def version(self) -> str:
        """Service version."""
        return SERVICE_VERSION

    def allowMethod(self, method: Any) -> bool:  # noqa: N802 (name required by QGIS)
        """Accept only POST: the polygon goes in the body."""
        return bool(method == QgsServerRequest.Method.PostMethod)

    def executeRequest(self, request: Any, response: Any, project: Any) -> None:  # noqa: N802
        """Handle the request and write the response status, type and body.

        It never lets an exception escape: QGIS Server hangs if that happens.
        """
        try:
            reply = self._reply(request)
        except Exception:  # noqa: BLE001 (last resort: the error is logged and a 500 is returned)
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
        # The `request` a Python service receives is a copy of the base
        # class: it loses the FastCGI body and `request.data()` comes back empty. The
        # request handler keeps the original.
        return bytes(self._server_iface.requestHandler().data())

    def _reference_data(self) -> ReferenceData:
        if self._data is None:
            self._data = load_reference_data(self._reference_dir)
        return self._data
