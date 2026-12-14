"""Validación del polígono antes de enviarlo a QGIS Server.

Usa las mismas funciones del núcleo que el servidor, así un polígono que la API
acepta es uno que el servidor puede analizar, y el mismo cuerpo da el mismo
error. Lo que solo el servidor sabe (si cae dentro del condado) se queda en el
servidor.
"""

from http import HTTPStatus

from site_check_api.errors import ApiError
from site_check_core import payload
from site_check_core.errors import InvalidGeometryError
from site_check_core.geometry import parse_geojson, prepare_site_geometry

_PAYLOAD_STATUS = {
    payload.INVALID_REQUEST: HTTPStatus.BAD_REQUEST,
    payload.REQUEST_TOO_LARGE: HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
}


def check_body_size(size: int) -> None:
    """Rechaza cuerpos mayores que `MAX_BODY_BYTES` del núcleo.

    Raises:
        ApiError: 413 `RequestTooLarge`.
    """
    try:
        payload.check_body_size(size)
    except payload.PayloadError as error:
        raise _api_error(error) from error


def validate_site_body(body: bytes) -> None:
    """Comprueba que el cuerpo sea un polígono GeoJSON válido.

    Args:
        body: Cuerpo de la petición.

    Raises:
        ApiError: 400 `InvalidRequest` si no es un objeto JSON, o 400
            `InvalidGeometryError` si el polígono no se puede analizar.
    """
    try:
        site = parse_geojson(payload.load_json_object(body))
        prepare_site_geometry(site.geometry, site.crs)
    except payload.PayloadError as error:
        raise _api_error(error) from error
    except InvalidGeometryError as error:
        raise ApiError(HTTPStatus.BAD_REQUEST, type(error).__name__, str(error)) from error


def _api_error(error: payload.PayloadError) -> ApiError:
    return ApiError(_PAYLOAD_STATUS[error.code], error.code, str(error))
