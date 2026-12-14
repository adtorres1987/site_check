"""FastAPI application: it validates the polygon and passes it to the SITECHECK service.

    uvicorn site_check_api.app:app --app-dir web/api

Routes:
    POST /api/analyze          GeoJSON → JSON result (same format as the server).
    POST /api/report?name=...  GeoJSON → PDF as a download.
    GET  /api/geocode?address= Address → up to 5 positions (Census Geocoder).
    GET  /api/health           The API is alive.
"""

import logging
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import asdict
from http import HTTPStatus
from typing import Annotated, Any

import httpx
from fastapi import FastAPI, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from site_check_api.errors import INTERNAL_ERROR, ApiError
from site_check_api.geocoder import CensusGeocoder, check_address
from site_check_api.log_privacy import protect_logs
from site_check_api.qgis_client import QgisServerClient, ServerReply
from site_check_api.settings import (
    GEOCODER_TIMEOUT_S,
    QGIS_SERVER_TIMEOUT_S,
    ApiSettings,
    settings_from_env,
)
from site_check_api.validation import check_body_size, validate_site_body

REPORT_FILE_PREFIX = "site-check"
_UNSAFE_FILE_CHARS = re.compile(r"[^A-Za-z0-9._-]+")
_LOG = logging.getLogger(__name__)


def create_app(
    settings: ApiSettings | None = None, transport: httpx.AsyncBaseTransport | None = None
) -> FastAPI:
    """Create the application.

    Args:
        settings: Settings; read from the environment by default.
        transport: HTTP transport to QGIS Server and the geocoder (the tests use
            a fake one).

    Returns:
        The FastAPI application.
    """
    settings = settings or settings_from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with (
            httpx.AsyncClient(transport=transport, timeout=QGIS_SERVER_TIMEOUT_S) as http,
            httpx.AsyncClient(transport=transport, timeout=GEOCODER_TIMEOUT_S) as geocoder_http,
        ):
            app.state.qgis = QgisServerClient(http, settings.qgis_server_url)
            app.state.geocoder = CensusGeocoder(geocoder_http, settings.geocoder_url)
            yield

    app = FastAPI(title="Site Check API", lifespan=lifespan)
    # Before CORS, so it sits inside it: that way the 500 also carries the CORS headers.
    app.middleware("http")(_internal_error_as_json)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["Content-Disposition"],
    )
    app.add_exception_handler(ApiError, _api_error_response)  # type: ignore[arg-type]
    _add_routes(app)
    return app


def _add_routes(app: FastAPI) -> None:
    @app.post("/api/analyze")
    async def analyze(request: Request) -> Response:
        body = await _site_body(request)
        return _forward(await _qgis(request).analyze(body))

    @app.post("/api/report")
    async def report(request: Request, name: Annotated[str, Query()] = "") -> Response:
        body = await _site_body(request)
        reply = await _qgis(request).report(body, name)
        response = _forward(reply)
        if reply.status == HTTPStatus.OK:
            response.headers["Content-Disposition"] = f'attachment; filename="{_file_name(name)}"'
        return response

    @app.get("/api/geocode")
    async def geocode(request: Request, address: Annotated[str, Query()] = "") -> dict[str, Any]:
        geocoder: CensusGeocoder = request.app.state.geocoder
        matches = await geocoder.search(check_address(address))
        return {"matches": [asdict(match) for match in matches]}

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}


async def _site_body(request: Request) -> bytes:
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        check_body_size(len(body))
    # Validating uses CPU (shapely, pyproj): in a thread, so it does not hold up other requests.
    await run_in_threadpool(validate_site_body, bytes(body))
    return bytes(body)


def _qgis(request: Request) -> QgisServerClient:
    client: QgisServerClient = request.app.state.qgis
    return client


def _forward(reply: ServerReply) -> Response:
    return Response(content=reply.body, status_code=reply.status, media_type=reply.content_type)


def _file_name(site_name: str) -> str:
    slug = _UNSAFE_FILE_CHARS.sub("-", site_name).strip("-")
    return f"{REPORT_FILE_PREFIX}-{slug}.pdf" if slug else f"{REPORT_FILE_PREFIX}.pdf"


async def _internal_error_as_json(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    try:
        return await call_next(request)
    except Exception:  # noqa: BLE001 (last resort: the error is logged and a 500 is returned)
        _LOG.exception("Unexpected error in %s %s", request.method, request.url.path)
        return JSONResponse(INTERNAL_ERROR.payload(), status_code=INTERNAL_ERROR.status)


async def _api_error_response(_: Request, error: ApiError) -> JSONResponse:
    return JSONResponse(error.payload(), status_code=error.status)


LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"

# uvicorn entry point: without this, the API's messages come out with no date or level.
logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
protect_logs()
app = create_app()
