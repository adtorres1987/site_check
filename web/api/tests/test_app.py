"""La API delante de un QGIS Server falso (httpx.MockTransport)."""

import asyncio
import json
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from site_check_api.app import create_app
from site_check_api.settings import ApiSettings
from site_check_core.settings import MAX_BODY_BYTES

TEST_POLYGONS = Path(__file__).resolve().parents[3] / "data" / "test_polygons"
INSIDE = (TEST_POLYGONS / "inside_very_high.geojson").read_bytes()
BOWTIE = (TEST_POLYGONS / "invalid_self_intersection.geojson").read_bytes()
SERVER_URL = "http://qgis.test/ows/"
ORIGIN = "http://localhost:3000"
RESULT = {"schema_version": 1, "layers": []}
PDF = b"%PDF-1.7 fake"

Handler = Callable[[httpx.Request], httpx.Response]


class FakeServer:
    """QGIS Server falso que guarda las peticiones que recibe."""

    def __init__(self, handler: Handler) -> None:
        self.requests: list[httpx.Request] = []
        self._handler = handler

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self._handler(request)


def _json_reply(status: int, payload: object) -> Handler:
    return lambda _: httpx.Response(status, json=payload)


def _pdf_reply(_: httpx.Request) -> httpx.Response:
    return httpx.Response(200, content=PDF, headers={"Content-Type": "application/pdf"})


def _client(server: FakeServer) -> Iterator[TestClient]:
    settings = ApiSettings(qgis_server_url=SERVER_URL, allowed_origins=(ORIGIN,))
    app = create_app(settings, transport=httpx.MockTransport(server))
    with TestClient(app) as client:
        yield client


@pytest.fixture
def ok_server() -> FakeServer:
    return FakeServer(_json_reply(200, RESULT))


@pytest.fixture
def client(ok_server: FakeServer) -> Iterator[TestClient]:
    yield from _client(ok_server)


def test_analyze_forwards_the_polygon_and_returns_the_server_json(
    client: TestClient, ok_server: FakeServer
) -> None:
    response = client.post("/api/analyze", content=INSIDE)

    assert response.status_code == 200
    assert response.json() == RESULT
    (sent,) = ok_server.requests
    assert sent.method == "POST"
    assert sent.url.params["SERVICE"] == "SITECHECK"
    assert sent.url.params["REQUEST"] == "Analyze"
    assert sent.content == INSIDE


def test_server_errors_reach_the_client_unchanged() -> None:
    error = {"error": "OutOfRegionError", "message": "outside"}
    for client in _client(FakeServer(_json_reply(422, error))):
        response = client.post("/api/analyze", content=INSIDE)

    assert response.status_code == 422
    assert response.json() == error


def test_invalid_polygon_is_rejected_without_calling_the_server(
    client: TestClient, ok_server: FakeServer
) -> None:
    response = client.post("/api/analyze", content=BOWTIE)

    assert response.status_code == 400
    assert response.json()["error"] == "InvalidGeometryError"
    assert ok_server.requests == []


def test_body_that_is_not_json_is_rejected(client: TestClient, ok_server: FakeServer) -> None:
    response = client.post("/api/analyze", content=b"not json")

    assert response.status_code == 400
    assert response.json()["error"] == "InvalidRequest"
    assert ok_server.requests == []


def test_json_that_is_not_an_object_is_rejected(client: TestClient) -> None:
    response = client.post("/api/analyze", content=b"[1, 2]")

    assert response.status_code == 400
    assert response.json()["error"] == "InvalidRequest"


def test_body_over_the_limit_is_rejected(client: TestClient, ok_server: FakeServer) -> None:
    response = client.post("/api/analyze", content=b" " * (MAX_BODY_BYTES + 1))

    assert response.status_code == 413
    assert response.json()["error"] == "RequestTooLarge"
    assert ok_server.requests == []


def test_report_returns_the_pdf_as_a_download() -> None:
    server = FakeServer(_pdf_reply)
    for client in _client(server):
        response = client.post("/api/report", params={"name": "APN 0297/141"}, content=INSIDE)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content == PDF
    disposition = response.headers["content-disposition"]
    assert disposition == 'attachment; filename="site-check-APN-0297-141.pdf"'
    assert server.requests[0].url.params["REQUEST"] == "Report"
    assert server.requests[0].url.params["NAME"] == "APN 0297/141"


def test_report_without_name_uses_a_default_file_name() -> None:
    for client in _client(FakeServer(_pdf_reply)):
        response = client.post("/api/report", content=INSIDE)

    assert response.headers["content-disposition"] == 'attachment; filename="site-check.pdf"'


def test_unreachable_server_is_a_503(caplog: pytest.LogCaptureFixture) -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    for client in _client(FakeServer(refuse)):
        response = client.post("/api/analyze", content=INSIDE)

    assert response.status_code == 503
    assert response.json()["error"] == "ServerUnavailable"
    assert "QGIS Server is not reachable" in caplog.text
    assert "connection refused" in caplog.text


def test_unexpected_server_reply_is_a_502(caplog: pytest.LogCaptureFixture) -> None:
    def xml(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<ServiceException/>", headers={"Content-Type": "text/xml"})

    for client in _client(FakeServer(xml)):
        response = client.post("/api/analyze", content=INSIDE)

    assert response.status_code == 502
    assert response.json()["error"] == "BadGateway"
    assert "QGIS Server replied 200 with 'text/xml'" in caplog.text


def test_server_failure_is_forwarded_and_logged(caplog: pytest.LogCaptureFixture) -> None:
    error = {"error": "LayerUnavailableError", "message": "Reference layer 'fhsz_sra' is gone"}
    for client in _client(FakeServer(_json_reply(503, error))):
        response = client.post("/api/analyze", content=INSIDE)

    assert response.status_code == 503
    assert response.json() == error
    assert "QGIS Server replied 503" in caplog.text
    assert "fhsz_sra" in caplog.text


def test_client_errors_are_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    error = {"error": "OutOfRegionError", "message": "outside"}
    for client in _client(FakeServer(_json_reply(422, error))):
        client.post("/api/analyze", content=INSIDE)
        client.post("/api/analyze", content=b"not json")

    assert [r for r in caplog.records if r.name.startswith("site_check_api")] == []


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_cors_allows_the_configured_origin(client: TestClient) -> None:
    response = client.options(
        "/api/analyze",
        headers={"Origin": ORIGIN, "Access-Control-Request-Method": "POST"},
    )

    assert response.headers["access-control-allow-origin"] == ORIGIN


def test_errors_are_json_objects(client: TestClient) -> None:
    response = client.post("/api/analyze", content=b"not json")

    assert isinstance(json.loads(response.content), dict)
    assert response.headers["content-type"] == "application/json"


def _crashing_server(_: httpx.Request) -> httpx.Response:
    raise RuntimeError("unexpected bug")


def test_unexpected_error_is_json_with_cors(caplog: pytest.LogCaptureFixture) -> None:
    """Regresión: un 500 en texto y sin CORS hacía que la web dijera "no se pudo conectar"."""
    for client in _client(FakeServer(_crashing_server)):
        response = client.post("/api/analyze", content=INSIDE, headers={"Origin": ORIGIN})

    assert response.status_code == 500
    assert response.json() == {
        "error": "InternalError",
        "message": "The analysis failed unexpectedly. Please try again later.",
    }
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert "unexpected bug" in caplog.text


def test_malformed_crs_is_a_clear_400(client: TestClient, ok_server: FakeServer) -> None:
    """Regresión: `crs` como texto daba 500 en la API."""
    site = json.loads(INSIDE)
    site["crs"] = "EPSG:4326"

    response = client.post("/api/analyze", content=json.dumps(site))

    assert response.status_code == 400
    assert response.json()["error"] == "InvalidGeometryError"
    assert ok_server.requests == []


SLOW_VALIDATION_S = 0.5


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_slow_validation_does_not_block_other_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regresión: validar un polígono pesado (CPU) frenaba todas las demás peticiones."""
    monkeypatch.setattr(
        "site_check_api.app.validate_site_body", lambda _: time.sleep(SLOW_VALIDATION_S)
    )
    settings = ApiSettings(qgis_server_url=SERVER_URL, allowed_origins=(ORIGIN,))
    app = create_app(settings, transport=httpx.MockTransport(FakeServer(_json_reply(200, RESULT))))
    finished: list[str] = []

    async def call(method: str, path: str) -> None:
        await http.request(method, path, content=INSIDE if method == "POST" else None)
        finished.append(path)

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://api.test") as http:
            analyze = asyncio.create_task(call("POST", "/api/analyze"))
            await asyncio.sleep(SLOW_VALIDATION_S / 5)
            await call("GET", "/api/health")
            await analyze

    assert finished == ["/api/health", "/api/analyze"]


GEOCODER_URL = "http://census.test/geocoder/locations/onelineaddress"


def test_geocode_returns_the_matches_of_an_address() -> None:
    match = {"matchedAddress": "385 N ARROWHEAD AVE", "coordinates": {"x": -117.29, "y": 34.11}}

    def route(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "census.test"
        return httpx.Response(200, json={"result": {"addressMatches": [match]}})

    settings = ApiSettings(
        qgis_server_url=SERVER_URL, allowed_origins=(ORIGIN,), geocoder_url=GEOCODER_URL
    )
    with TestClient(create_app(settings, transport=httpx.MockTransport(route))) as client:
        response = client.get(
            "/api/geocode", params={"address": "385 N Arrowhead Ave"}, headers={"Origin": ORIGIN}
        )

    assert response.status_code == 200
    assert response.json() == {
        "matches": [{"address": "385 N ARROWHEAD AVE", "lon": -117.29, "lat": 34.11}]
    }
    assert response.headers["access-control-allow-origin"] == ORIGIN


def test_geocode_rejects_an_empty_address(client: TestClient) -> None:
    response = client.get("/api/geocode", params={"address": " "})

    assert response.status_code == 400
    assert response.json()["error"] == "InvalidRequest"
