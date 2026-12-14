"""Los logs no guardan lo que escribe el usuario en la URL (direcciones, nombres de terreno)."""

import logging

from site_check_api.log_privacy import QueryStringFilter, protect_logs


def _access_record(path: str) -> logging.LogRecord:
    # Así arma uvicorn cada línea de su access log.
    args = ("172.24.0.1:64796", "GET", path, "1.1", 200)
    return logging.LogRecord(
        "uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d', args, None
    )


def test_access_log_keeps_the_path_but_not_the_query() -> None:
    record = _access_record("/api/geocode?address=385+N+Arrowhead+Ave")

    assert QueryStringFilter().filter(record)
    assert record.getMessage() == '172.24.0.1:64796 - "GET /api/geocode HTTP/1.1" 200'


def test_access_log_without_a_query_is_unchanged() -> None:
    record = _access_record("/api/health")

    QueryStringFilter().filter(record)

    assert record.getMessage() == '172.24.0.1:64796 - "GET /api/health HTTP/1.1" 200'


def test_protect_logs_filters_uvicorn_and_quiets_httpx() -> None:
    protect_logs()

    access = logging.getLogger("uvicorn.access")
    assert any(isinstance(f, QueryStringFilter) for f in access.filters)
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING
