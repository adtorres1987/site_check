"""Logic of the SITECHECK service, with no QGIS dependencies.

`service.py` only translates between QGIS Server and this module. That way the
service rules (which requests exist, which HTTP status each error gets) are tested
without starting QGIS Server.
"""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from http import HTTPStatus
from pathlib import Path

from site_check_core.errors import (
    InvalidGeometryError,
    LayerUnavailableError,
    OutOfRegionError,
    SiteCheckError,
    SiteTooLargeError,
    SiteTooSmallError,
)
from site_check_core.geometry import parse_geojson
from site_check_core.layers import LayerRegistry, load_manifest
from site_check_core.overlay import SiteCheckResult, analyze_site
from site_check_core.payload import (
    INVALID_REQUEST,
    REQUEST_TOO_LARGE,
    PayloadError,
    check_body_size,
    load_json_object,
)
from site_check_core.report import build_report
from site_check_core.serialize import error_to_dict, result_to_dict
from site_check_core.sources import GeoPackageLayerSource, ReferenceLayerSource

ANALYZE_REQUEST = "Analyze"
REPORT_REQUEST = "Report"
JSON_CONTENT_TYPE = "application/json"
PDF_CONTENT_TYPE = "application/pdf"
DEFAULT_SITE_NAME = "Site"
MANIFEST_FILE_NAME = "manifest.json"
INTERNAL_ERROR = {
    "error": "InternalError",
    "message": "The analysis failed unexpectedly. Please try again later.",
}
"""Answer to an unexpected error; the details go to the log, not to the client."""
_LOG = logging.getLogger(__name__)

_PAYLOAD_STATUS = {
    INVALID_REQUEST: HTTPStatus.BAD_REQUEST,
    REQUEST_TOO_LARGE: HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
}

_ERROR_STATUS: dict[type[SiteCheckError], HTTPStatus] = {
    InvalidGeometryError: HTTPStatus.BAD_REQUEST,
    OutOfRegionError: HTTPStatus.UNPROCESSABLE_ENTITY,
    SiteTooLargeError: HTTPStatus.UNPROCESSABLE_ENTITY,
    SiteTooSmallError: HTTPStatus.UNPROCESSABLE_ENTITY,
    LayerUnavailableError: HTTPStatus.SERVICE_UNAVAILABLE,
}


class _RequestError(Exception):
    """Malformed request, caught before it reaches the core."""

    def __init__(self, status: HTTPStatus, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code


@dataclass(frozen=True)
class SiteCheckRequest:
    """A request to the service.

    Attributes:
        name: Value of `REQUEST` (`Analyze` or `Report`, case-insensitive).
        body: POST body: the polygon as GeoJSON.
        site_name: Site title in the PDF; empty uses `DEFAULT_SITE_NAME`.
    """

    name: str
    body: bytes
    site_name: str = ""


@dataclass(frozen=True)
class ReferenceData:
    """Reference layers that live on the server."""

    registry: LayerRegistry
    source: ReferenceLayerSource


@dataclass(frozen=True)
class ServiceResponse:
    """Response ready to be written to QGIS Server."""

    status: int
    content_type: str
    body: bytes


def load_reference_data(folder: Path) -> ReferenceData:
    """Load the manifest of a reference data folder.

    Args:
        folder: Folder with `manifest.json` and its GeoPackages.

    Returns:
        The layer registry and a GeoPackage source over it.

    Raises:
        LayerUnavailableError: If the manifest is missing or cannot be read.
    """
    registry = load_manifest(folder / MANIFEST_FILE_NAME)
    return ReferenceData(registry=registry, source=GeoPackageLayerSource(registry))


def handle_request(
    request: SiteCheckRequest, data: ReferenceData, generated_at: datetime
) -> ServiceResponse:
    """Handle an `Analyze` (JSON) or `Report` (PDF) request.

    Args:
        request: The request received.
        data: The server's reference layers.
        generated_at: Date printed in the PDF.

    Returns:
        The response, also on errors (JSON with `error` and `message`).
        It never raises: an uncaught exception leaves QGIS Server hanging.
    """
    try:
        return _handle(request, data, generated_at)
    except Exception:  # noqa: BLE001 (last resort: the error is logged and a 500 is returned)
        _LOG.exception("Unexpected error in SITECHECK %s", request.name)
        return internal_error_response()


def _handle(
    request: SiteCheckRequest, data: ReferenceData, generated_at: datetime
) -> ServiceResponse:
    try:
        render = _renderer(request, generated_at)
        result = _analyze(request.body, data)
    except _RequestError as error:
        return _error_response(error.status, {"error": error.code, "message": str(error)})
    except SiteCheckError as error:
        return _error_response(_status_for(error), error_to_dict(error))
    return render(result)


def unavailable_response(error: SiteCheckError) -> ServiceResponse:
    """503 response when the server cannot load its reference data.

    Args:
        error: Error reading the manifest (e.g. `LayerUnavailableError`).

    Returns:
        A 503 response with the error as JSON.
    """
    return _error_response(HTTPStatus.SERVICE_UNAVAILABLE, error_to_dict(error))


def internal_error_response() -> ServiceResponse:
    """500 JSON response for an unexpected error, with no internal details."""
    return _error_response(HTTPStatus.INTERNAL_SERVER_ERROR, INTERNAL_ERROR)


def _renderer(
    request: SiteCheckRequest, generated_at: datetime
) -> Callable[[SiteCheckResult], ServiceResponse]:
    name = request.name.casefold()
    if name == ANALYZE_REQUEST.casefold():
        return _json_response
    if name == REPORT_REQUEST.casefold():
        title = request.site_name.strip() or DEFAULT_SITE_NAME
        return lambda result: ServiceResponse(
            HTTPStatus.OK, PDF_CONTENT_TYPE, build_report(result, title, generated_at)
        )
    raise _RequestError(
        HTTPStatus.BAD_REQUEST,
        "UnknownRequest",
        f"Unknown REQUEST '{request.name}'. Use {ANALYZE_REQUEST} or {REPORT_REQUEST}.",
    )


def _analyze(body: bytes, data: ReferenceData) -> SiteCheckResult:
    try:
        check_body_size(len(body))
        payload = load_json_object(body)
    except PayloadError as error:
        raise _RequestError(_PAYLOAD_STATUS[error.code], error.code, str(error)) from error
    return analyze_site(parse_geojson(payload), data.source, data.registry)


def _status_for(error: SiteCheckError) -> HTTPStatus:
    for error_type, status in _ERROR_STATUS.items():
        if isinstance(error, error_type):
            return status
    return HTTPStatus.INTERNAL_SERVER_ERROR


def _json_response(result: SiteCheckResult) -> ServiceResponse:
    body = json.dumps(result_to_dict(result)).encode()
    return ServiceResponse(HTTPStatus.OK, JSON_CONTENT_TYPE, body)


def _error_response(status: HTTPStatus, payload: dict[str, str]) -> ServiceResponse:
    return ServiceResponse(status, JSON_CONTENT_TYPE, json.dumps(payload).encode())
