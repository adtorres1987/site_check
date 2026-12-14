"""Client of the QGIS Server SITECHECK service.

It logs only server failures (no answer, 5xx or an unexpected response);
client errors (4xx) are normal and are not logged.
"""

import logging
from dataclasses import dataclass
from http import HTTPStatus

import httpx

from site_check_api.errors import ApiError

SERVICE_NAME = "SITECHECK"
JSON_CONTENT_TYPE = "application/json"
PDF_CONTENT_TYPE = "application/pdf"
LOGGED_BODY_CHARS = 500
"""Characters of the QGIS Server response copied to the log on a failure."""
_LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class ServerReply:
    """QGIS Server response, ready to forward to the client."""

    status: int
    content_type: str
    body: bytes


class QgisServerClient:
    """Send polygons to the SITECHECK service."""

    def __init__(self, http: httpx.AsyncClient, url: str) -> None:
        """Create the client.

        Args:
            http: Shared HTTP client (with its timeout).
            url: QGIS Server `/ows/` URL.
        """
        self._http = http
        self._url = url

    async def analyze(self, body: bytes) -> ServerReply:
        """Ask for the analysis as JSON (`REQUEST=Analyze`).

        Raises:
            ApiError: 503 if the server does not answer, 502 if it answers something unexpected.
        """
        return await self._post({"REQUEST": "Analyze"}, body, JSON_CONTENT_TYPE)

    async def report(self, body: bytes, site_name: str) -> ServerReply:
        """Ask for the PDF report (`REQUEST=Report`), titled with `site_name`.

        Raises:
            ApiError: 503 if the server does not answer, 502 if it answers something unexpected.
        """
        return await self._post({"REQUEST": "Report", "NAME": site_name}, body, PDF_CONTENT_TYPE)

    async def _post(self, params: dict[str, str], body: bytes, success_type: str) -> ServerReply:
        try:
            response = await self._http.post(
                self._url,
                params={"SERVICE": SERVICE_NAME, **params},
                content=body,
                headers={"Content-Type": JSON_CONTENT_TYPE},
            )
        except httpx.TransportError as error:
            _LOG.warning("QGIS Server is not reachable: %r", error)
            raise ApiError(
                HTTPStatus.SERVICE_UNAVAILABLE,
                "ServerUnavailable",
                "The analysis server is not responding. Try again in a minute.",
            ) from error
        return _checked_reply(response, success_type)


def _checked_reply(response: httpx.Response, success_type: str) -> ServerReply:
    content_type = response.headers.get("Content-Type", "").split(";")[0].strip()
    expected = success_type if response.status_code == HTTPStatus.OK else JSON_CONTENT_TYPE
    if content_type != expected:
        _log_failure(response, content_type)
        raise ApiError(
            HTTPStatus.BAD_GATEWAY,
            "BadGateway",
            f"The analysis server replied {response.status_code} with '{content_type}'.",
        )
    if response.status_code >= HTTPStatus.INTERNAL_SERVER_ERROR:
        _log_failure(response, content_type)
    return ServerReply(response.status_code, content_type, response.content)


def _log_failure(response: httpx.Response, content_type: str) -> None:
    body = response.content[:LOGGED_BODY_CHARS].decode(errors="replace")
    _LOG.warning("QGIS Server replied %s with '%s': %s", response.status_code, content_type, body)
