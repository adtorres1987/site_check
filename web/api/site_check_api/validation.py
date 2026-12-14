"""Validation of the polygon before it is sent to QGIS Server.

It uses the same core functions as the server, so a polygon the API
accepts is one the server can analyze, and the same body gets the same
error. What only the server knows (whether it is inside the county) stays on the
server.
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
    """Reject bodies larger than the core's `MAX_BODY_BYTES`.

    Raises:
        ApiError: 413 `RequestTooLarge`.
    """
    try:
        payload.check_body_size(size)
    except payload.PayloadError as error:
        raise _api_error(error) from error


def validate_site_body(body: bytes) -> None:
    """Check that the body is a valid GeoJSON polygon.

    Args:
        body: Request body.

    Raises:
        ApiError: 400 `InvalidRequest` if it is not a JSON object, or 400
            `InvalidGeometryError` if the polygon cannot be analyzed.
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
