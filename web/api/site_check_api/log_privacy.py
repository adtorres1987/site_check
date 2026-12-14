"""Keep the logs from storing what the user types in the URL.

The address search (`/api/geocode?address=...`) and the report name
(`/api/report?name=...`) go in the query string. The uvicorn access log and the
httpx log would copy it whole; here it is removed and only the path is kept.
"""

import logging

ACCESS_LOGGER = "uvicorn.access"
HTTPX_LOGGER = "httpx"
_PATH_ARG = 2
"""Position of the path in the arguments of a uvicorn access log line."""


class QueryStringFilter(logging.Filter):
    """Remove the query string from the path in the uvicorn access log lines."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Let the line through, with the path without `?...`."""
        args = record.args
        if not isinstance(args, tuple) or len(args) <= _PATH_ARG:
            return True
        path = args[_PATH_ARG]
        if isinstance(path, str):
            record.args = (*args[:_PATH_ARG], path.split("?", 1)[0], *args[_PATH_ARG + 1 :])
        return True


def protect_logs() -> None:
    """Filter the uvicorn access log and set httpx to WARNING (its INFO copies every URL)."""
    access = logging.getLogger(ACCESS_LOGGER)
    if not any(isinstance(existing, QueryStringFilter) for existing in access.filters):
        access.addFilter(QueryStringFilter())
    logging.getLogger(HTTPX_LOGGER).setLevel(logging.WARNING)
