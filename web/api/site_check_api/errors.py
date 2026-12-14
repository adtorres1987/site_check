"""API errors, in the same JSON format as the SITECHECK service."""

from http import HTTPStatus


class ApiError(Exception):
    """Error the API returns as `{"error": code, "message": ...}`.

    Attributes:
        status: HTTP status of the response.
        code: Short error name (e.g. `InvalidRequest`).
    """

    def __init__(self, status: HTTPStatus, code: str, message: str) -> None:
        """Create the error.

        Args:
            status: HTTP status of the response.
            code: Short error name.
            message: Explanation for the user.
        """
        super().__init__(message)
        self.status = status
        self.code = code

    def payload(self) -> dict[str, str]:
        """JSON body of the response."""
        return {"error": self.code, "message": str(self)}


INTERNAL_ERROR = ApiError(
    HTTPStatus.INTERNAL_SERVER_ERROR,
    "InternalError",
    "The analysis failed unexpectedly. Please try again later.",
)
"""Answer to an unexpected error (same text as the server); the details go to the log."""
