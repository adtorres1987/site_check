"""Lógica del servicio SITECHECK, sin dependencias de QGIS.

`service.py` solo traduce entre QGIS Server y este módulo. Así las reglas del
servicio (qué peticiones existen, qué código HTTP da cada error) se prueban sin
levantar QGIS Server.
"""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from http import HTTPStatus
from pathlib import Path
from typing import Any

from site_check_core.errors import (
    InvalidGeometryError,
    LayerUnavailableError,
    OutOfRegionError,
    SiteCheckError,
    SiteTooLargeError,
)
from site_check_core.geometry import parse_geojson
from site_check_core.layers import LayerRegistry, load_manifest
from site_check_core.overlay import SiteCheckResult, analyze_site
from site_check_core.report import build_report
from site_check_core.serialize import error_to_dict, result_to_dict
from site_check_core.sources import GeoPackageLayerSource, ReferenceLayerSource

ANALYZE_REQUEST = "Analyze"
REPORT_REQUEST = "Report"
JSON_CONTENT_TYPE = "application/json"
PDF_CONTENT_TYPE = "application/pdf"
DEFAULT_SITE_NAME = "Site"
MANIFEST_FILE_NAME = "manifest.json"
MAX_BODY_BYTES = 5 * 1024 * 1024
"""Tamaño máximo del cuerpo (5 MiB): sobra para el polígono de un terreno."""
INTERNAL_ERROR = {
    "error": "InternalError",
    "message": "The analysis failed unexpectedly. Please try again later.",
}
"""Respuesta a un error inesperado; el detalle va al log, no al cliente."""
_LOG = logging.getLogger(__name__)

_ERROR_STATUS: dict[type[SiteCheckError], HTTPStatus] = {
    InvalidGeometryError: HTTPStatus.BAD_REQUEST,
    OutOfRegionError: HTTPStatus.UNPROCESSABLE_ENTITY,
    SiteTooLargeError: HTTPStatus.UNPROCESSABLE_ENTITY,
    LayerUnavailableError: HTTPStatus.SERVICE_UNAVAILABLE,
}


class _RequestError(Exception):
    """Petición mal formada, antes de llegar al núcleo."""

    def __init__(self, status: HTTPStatus, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code


@dataclass(frozen=True)
class SiteCheckRequest:
    """Una petición al servicio.

    Attributes:
        name: Valor de `REQUEST` (`Analyze` o `Report`, sin importar mayúsculas).
        body: Cuerpo del POST: el polígono en GeoJSON.
        site_name: Título del terreno en el PDF; vacío usa `DEFAULT_SITE_NAME`.
    """

    name: str
    body: bytes
    site_name: str = ""


@dataclass(frozen=True)
class ReferenceData:
    """Capas de referencia que viven en el servidor."""

    registry: LayerRegistry
    source: ReferenceLayerSource


@dataclass(frozen=True)
class ServiceResponse:
    """Respuesta lista para escribir en QGIS Server."""

    status: int
    content_type: str
    body: bytes


def load_reference_data(folder: Path) -> ReferenceData:
    """Carga el manifiesto de una carpeta de datos de referencia.

    Args:
        folder: Carpeta con `manifest.json` y sus GeoPackage.

    Returns:
        El registro de capas y una fuente GeoPackage sobre él.

    Raises:
        LayerUnavailableError: Si el manifiesto falta o no se puede leer.
    """
    registry = load_manifest(folder / MANIFEST_FILE_NAME)
    return ReferenceData(registry=registry, source=GeoPackageLayerSource(registry))


def handle_request(
    request: SiteCheckRequest, data: ReferenceData, generated_at: datetime
) -> ServiceResponse:
    """Atiende una petición `Analyze` (JSON) o `Report` (PDF).

    Args:
        request: Petición recibida.
        data: Capas de referencia del servidor.
        generated_at: Fecha que se imprime en el PDF.

    Returns:
        La respuesta, también en caso de error (JSON con `error` y `message`).
        Nunca lanza: una excepción sin capturar deja QGIS Server colgado.
    """
    try:
        return _handle(request, data, generated_at)
    except Exception:  # noqa: BLE001 (última red: el error se registra y se responde 500)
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
    """Respuesta 503 cuando el servidor no puede cargar sus datos de referencia.

    Args:
        error: Error al leer el manifiesto (p. ej. `LayerUnavailableError`).

    Returns:
        Una respuesta 503 con el error en JSON.
    """
    return _error_response(HTTPStatus.SERVICE_UNAVAILABLE, error_to_dict(error))


def internal_error_response() -> ServiceResponse:
    """Respuesta 500 en JSON para un error inesperado, sin detalles internos."""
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
    if len(body) > MAX_BODY_BYTES:
        raise _RequestError(
            HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            "RequestTooLarge",
            f"The request body is larger than {MAX_BODY_BYTES} bytes.",
        )
    site = parse_geojson(_json_object(body))
    return analyze_site(site, data.source, data.registry)


def _json_object(body: bytes) -> dict[str, Any]:
    try:
        payload = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise _RequestError(
            HTTPStatus.BAD_REQUEST, "InvalidRequest", f"The body is not valid JSON: {error}"
        ) from error
    if not isinstance(payload, dict):
        raise _RequestError(
            HTTPStatus.BAD_REQUEST, "InvalidRequest", "The body must be a GeoJSON object."
        )
    return payload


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
