"""Reading the body of a request that carries a polygon (server and web API).

Both HTTP adapters share these rules, so the same body gets the same error.
Each one maps `PayloadError.code` to its HTTP status.
"""

import json
from typing import Any

from site_check_core.settings import MAX_BODY_BYTES

INVALID_REQUEST = "InvalidRequest"
"""The body is not a JSON object."""
REQUEST_TOO_LARGE = "RequestTooLarge"
"""The body is larger than `MAX_BODY_BYTES`."""


class PayloadError(ValueError):
    """The request body cannot be read as a GeoJSON object.

    Attributes:
        code: `INVALID_REQUEST` or `REQUEST_TOO_LARGE`; it goes in the JSON `error` field.
    """

    def __init__(self, code: str, message: str) -> None:
        """Create the error.

        Args:
            code: Short error code.
            message: Explanation for the user.
        """
        super().__init__(message)
        self.code = code


def check_body_size(size: int) -> None:
    """Reject bodies larger than `MAX_BODY_BYTES`.

    Args:
        size: Bytes read so far.

    Raises:
        PayloadError: `REQUEST_TOO_LARGE`.
    """
    if size > MAX_BODY_BYTES:
        raise PayloadError(
            REQUEST_TOO_LARGE, f"The request body is larger than {MAX_BODY_BYTES} bytes."
        )


def load_json_object(body: bytes) -> dict[str, Any]:
    """Read the body as a JSON object.

    Args:
        body: Full request body.

    Returns:
        The JSON object.

    Raises:
        PayloadError: `INVALID_REQUEST` if it is not JSON or not an object.
    """
    try:
        payload = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise PayloadError(INVALID_REQUEST, f"The body is not valid JSON: {error}") from error
    if not isinstance(payload, dict):
        raise PayloadError(INVALID_REQUEST, "The body must be a GeoJSON object.")
    return payload
