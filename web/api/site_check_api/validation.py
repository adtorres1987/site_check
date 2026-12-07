"""Validación del polígono antes de enviarlo a QGIS Server.

Usa las mismas funciones del núcleo que el servidor, así un polígono que la API
acepta es uno que el servidor puede analizar. Lo que solo el servidor sabe
(si cae dentro del condado) se queda en el servidor.
"""

import json
from http import HTTPStatus
from typing import Any

from site_check_api.errors import ApiError
from site_check_api.settings import MAX_BODY_BYTES
from site_check_core.errors import InvalidGeometryError
from site_check_core.geometry import parse_geojson, prepare_site_geometry


def check_body_size(size: int) -> None:
    """Rechaza cuerpos mayores que `MAX_BODY_BYTES`.

    Raises:
        ApiError: 413 `RequestTooLarge`.
    """
    if size > MAX_BODY_BYTES:
        raise ApiError(
            HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            "RequestTooLarge",
            f"The request body is larger than {MAX_BODY_BYTES} bytes.",
        )


def validate_site_body(body: bytes) -> None:
    """Comprueba que el cuerpo sea un polígono GeoJSON válido.

    Args:
        body: Cuerpo de la petición.

    Raises:
        ApiError: 400 `InvalidRequest` si no es un objeto JSON, o 400
            `InvalidGeometryError` si el polígono no se puede analizar.
    """
    try:
        site = parse_geojson(_json_object(body))
        prepare_site_geometry(site.geometry, site.crs)
    except InvalidGeometryError as error:
        raise ApiError(HTTPStatus.BAD_REQUEST, type(error).__name__, str(error)) from error


def _json_object(body: bytes) -> dict[str, Any]:
    try:
        payload = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ApiError(
            HTTPStatus.BAD_REQUEST, "InvalidRequest", f"The body is not valid JSON: {error}"
        ) from error
    if not isinstance(payload, dict):
        raise ApiError(
            HTTPStatus.BAD_REQUEST, "InvalidRequest", "The body must be a GeoJSON object."
        )
    return payload
