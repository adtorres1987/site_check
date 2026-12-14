"""Lectura del cuerpo de una petición con un polígono (servidor y API web).

Los dos adaptadores HTTP comparten estas reglas para dar el mismo error ante el
mismo cuerpo. Cada uno traduce `PayloadError.code` a su código HTTP.
"""

import json
from typing import Any

from site_check_core.settings import MAX_BODY_BYTES

INVALID_REQUEST = "InvalidRequest"
"""El cuerpo no es un objeto JSON."""
REQUEST_TOO_LARGE = "RequestTooLarge"
"""El cuerpo supera `MAX_BODY_BYTES`."""


class PayloadError(ValueError):
    """El cuerpo de la petición no se puede leer como un objeto GeoJSON.

    Attributes:
        code: `INVALID_REQUEST` o `REQUEST_TOO_LARGE`; va en el campo `error` del JSON.
    """

    def __init__(self, code: str, message: str) -> None:
        """Crea el error.

        Args:
            code: Código corto del error.
            message: Explicación para el usuario.
        """
        super().__init__(message)
        self.code = code


def check_body_size(size: int) -> None:
    """Rechaza cuerpos mayores que `MAX_BODY_BYTES`.

    Args:
        size: Bytes leídos hasta ahora.

    Raises:
        PayloadError: `REQUEST_TOO_LARGE`.
    """
    if size > MAX_BODY_BYTES:
        raise PayloadError(
            REQUEST_TOO_LARGE, f"The request body is larger than {MAX_BODY_BYTES} bytes."
        )


def load_json_object(body: bytes) -> dict[str, Any]:
    """Lee el cuerpo como un objeto JSON.

    Args:
        body: Cuerpo completo de la petición.

    Returns:
        El objeto JSON.

    Raises:
        PayloadError: `INVALID_REQUEST` si no es JSON o no es un objeto.
    """
    try:
        payload = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise PayloadError(INVALID_REQUEST, f"The body is not valid JSON: {error}") from error
    if not isinstance(payload, dict):
        raise PayloadError(INVALID_REQUEST, "The body must be a GeoJSON object.")
    return payload
