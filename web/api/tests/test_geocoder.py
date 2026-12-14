"""El buscador de direcciones delante de un Census Geocoder falso (httpx.MockTransport)."""

import asyncio
import logging
from collections.abc import Callable

import httpx
import pytest

from site_check_api.errors import ApiError
from site_check_api.geocoder import AddressMatch, CensusGeocoder, check_address
from site_check_api.settings import MAX_ADDRESS_CHARS, MAX_GEOCODE_MATCHES

GEOCODER_URL = "http://census.test/geocoder/locations/onelineaddress"
ADDRESS = "385 N Arrowhead Ave, San Bernardino, CA"


def _census_reply(*matches: tuple[str, float, float]) -> dict[str, object]:
    return {
        "result": {
            "input": {"address": {"address": ADDRESS}},
            "addressMatches": [
                {"matchedAddress": text, "coordinates": {"x": lon, "y": lat}}
                for text, lon, lat in matches
            ],
        }
    }


def _search(handler: Callable[[httpx.Request], httpx.Response], address: str) -> list[AddressMatch]:
    async def run() -> list[AddressMatch]:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            return await CensusGeocoder(http, GEOCODER_URL).search(address)

    return asyncio.run(run())


def test_search_asks_the_census_for_one_line_address_in_json() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=_census_reply())

    _search(handler, ADDRESS)

    (sent,) = requests
    assert str(sent.url).startswith(GEOCODER_URL)
    assert sent.url.params["address"] == ADDRESS
    assert sent.url.params["benchmark"] == "Public_AR_Current"
    assert sent.url.params["format"] == "json"


def test_search_returns_each_match_in_lon_lat() -> None:
    reply = _census_reply(("385 N ARROWHEAD AVE, SAN BERNARDINO, CA, 92415", -117.2896, 34.1063))

    matches = _search(lambda _: httpx.Response(200, json=reply), ADDRESS)

    assert matches == [
        AddressMatch(
            address="385 N ARROWHEAD AVE, SAN BERNARDINO, CA, 92415", lon=-117.2896, lat=34.1063
        )
    ]


def test_search_keeps_at_most_the_first_matches() -> None:
    many = [(f"{n} MAIN ST", -117.0, 34.0) for n in range(MAX_GEOCODE_MATCHES + 3)]

    matches = _search(lambda _: httpx.Response(200, json=_census_reply(*many)), ADDRESS)

    assert len(matches) == MAX_GEOCODE_MATCHES


def test_no_match_is_an_empty_list() -> None:
    assert _search(lambda _: httpx.Response(200, json=_census_reply()), ADDRESS) == []


def test_unreachable_geocoder_is_a_503() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    with pytest.raises(ApiError) as caught:
        _search(handler, ADDRESS)

    assert caught.value.status == 503
    assert caught.value.code == "GeocoderUnavailable"


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(500, text="boom"),
        httpx.Response(200, text="<html>not json</html>"),
        httpx.Response(200, json={"result": {"addressMatches": [{"coordinates": {}}]}}),
    ],
)
def test_unexpected_geocoder_reply_is_a_502(response: httpx.Response) -> None:
    with pytest.raises(ApiError) as caught:
        _search(lambda _: response, ADDRESS)

    assert caught.value.status == 502
    assert caught.value.code == "GeocoderError"


def test_failures_are_logged_without_the_address(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING)

    with pytest.raises(ApiError):
        _search(lambda _: httpx.Response(500, text="boom"), ADDRESS)

    assert "500" in caplog.text
    assert "Arrowhead" not in caplog.text


@pytest.mark.parametrize("address", ["", "   ", "x" * (MAX_ADDRESS_CHARS + 1)])
def test_check_address_rejects_empty_or_too_long_text(address: str) -> None:
    with pytest.raises(ApiError) as caught:
        check_address(address)

    assert caught.value.status == 400
    assert caught.value.code == "InvalidRequest"


def test_check_address_trims_spaces() -> None:
    assert check_address(f"  {ADDRESS} ") == ADDRESS
