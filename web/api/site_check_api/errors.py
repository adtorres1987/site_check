"""Errores de la API, con el mismo formato JSON que el servicio SITECHECK."""

from http import HTTPStatus


class ApiError(Exception):
    """Error que la API devuelve como `{"error": code, "message": ...}`.

    Attributes:
        status: Código HTTP de la respuesta.
        code: Nombre corto del error (p. ej. `InvalidRequest`).
    """

    def __init__(self, status: HTTPStatus, code: str, message: str) -> None:
        """Crea el error.

        Args:
            status: Código HTTP de la respuesta.
            code: Nombre corto del error.
            message: Explicación para el usuario.
        """
        super().__init__(message)
        self.status = status
        self.code = code

    def payload(self) -> dict[str, str]:
        """Cuerpo JSON de la respuesta."""
        return {"error": self.code, "message": str(self)}


INTERNAL_ERROR = ApiError(
    HTTPStatus.INTERNAL_SERVER_ERROR,
    "InternalError",
    "The analysis failed unexpectedly. Please try again later.",
)
"""Respuesta a un error inesperado (mismo texto que el servidor); el detalle va al log."""
