"""Que los logs no guarden lo que el usuario escribe en la URL.

La búsqueda de direcciones (`/api/geocode?address=...`) y el nombre del reporte
(`/api/report?name=...`) van en la query string. El access log de uvicorn y el
log de httpx la copiarían entera; aquí se quita y queda solo la ruta.
"""

import logging

ACCESS_LOGGER = "uvicorn.access"
HTTPX_LOGGER = "httpx"
_PATH_ARG = 2
"""Posición de la ruta en los argumentos de una línea del access log de uvicorn."""


class QueryStringFilter(logging.Filter):
    """Quita la query string de la ruta en las líneas del access log de uvicorn."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Deja pasar la línea, con la ruta sin `?...`."""
        args = record.args
        if not isinstance(args, tuple) or len(args) <= _PATH_ARG:
            return True
        path = args[_PATH_ARG]
        if isinstance(path, str):
            record.args = (*args[:_PATH_ARG], path.split("?", 1)[0], *args[_PATH_ARG + 1 :])
        return True


def protect_logs() -> None:
    """Filtra el access log de uvicorn y deja httpx en WARNING (su INFO copia cada URL)."""
    access = logging.getLogger(ACCESS_LOGGER)
    if not any(isinstance(existing, QueryStringFilter) for existing in access.filters):
        access.addFilter(QueryStringFilter())
    logging.getLogger(HTTPX_LOGGER).setLevel(logging.WARNING)
