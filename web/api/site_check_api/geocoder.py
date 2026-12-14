"""Address search: the U.S. Census Geocoder, called from the API.

The Census Geocoder does not accept calls from the browser (it has no CORS), so
the web asks the API. It is free and needs no key, and it only understands street
addresses ("123 Main St, Fontana, CA"), not place names.

The address the user types is neither stored nor logged: on a failure,
the log only has the geocoder's HTTP status.
"""

import logging
from dataclasses import dataclass
from http import HTTPStatus
from typing import Any

import httpx

from site_check_api.errors import ApiError
from site_check_api.settings import GEOCODER_BENCHMARK, MAX_ADDRESS_CHARS, MAX_GEOCODE_MATCHES

_LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class AddressMatch:
    """An address found, with its position in EPSG:4326."""

    address: str
    lon: float
    lat: float


def check_address(address: str) -> str:
    """Trim the spaces at both ends and check that there is something to search.

    Raises:
        ApiError: 400 if it is empty or longer than `MAX_ADDRESS_CHARS` characters.
    """
    trimmed = address.strip()
    if not trimmed:
        raise ApiError(HTTPStatus.BAD_REQUEST, "InvalidRequest", "Type an address to search.")
    if len(trimmed) > MAX_ADDRESS_CHARS:
        raise ApiError(
            HTTPStatus.BAD_REQUEST,
            "InvalidRequest",
            f"The address is longer than {MAX_ADDRESS_CHARS} characters.",
        )
    return trimmed


class CensusGeocoder:
    """Client of the Census Geocoder `locations/onelineaddress` endpoint."""

    def __init__(self, http: httpx.AsyncClient, url: str) -> None:
        """Create the client.

        Args:
            http: Shared HTTP client (with its timeout).
            url: URL of `locations/onelineaddress`.
        """
        self._http = http
        self._url = url

    async def search(self, address: str) -> list[AddressMatch]:
        """Search an address.

        Returns:
            Up to `MAX_GEOCODE_MATCHES` matches, in the Census order; empty if there are none.

        Raises:
            ApiError: 503 if the geocoder does not answer, 502 if it answers something unexpected.
        """
        params = {"address": address, "benchmark": GEOCODER_BENCHMARK, "format": "json"}
        try:
            response = await self._http.get(self._url, params=params)
        except httpx.TransportError as error:
            _LOG.warning("The geocoder is not reachable: %s", type(error).__name__)
            raise ApiError(
                HTTPStatus.SERVICE_UNAVAILABLE,
                "GeocoderUnavailable",
                "The address search is not responding. Try again in a minute.",
            ) from error
        return _matches(response)


def _matches(response: httpx.Response) -> list[AddressMatch]:
    try:
        response.raise_for_status()
        found = response.json()["result"]["addressMatches"][:MAX_GEOCODE_MATCHES]
        return [_match(entry) for entry in found]
    except (httpx.HTTPStatusError, ValueError, KeyError, TypeError) as error:
        _LOG.warning("The geocoder replied %s: %s", response.status_code, type(error).__name__)
        raise ApiError(
            HTTPStatus.BAD_GATEWAY,
            "GeocoderError",
            "The address search replied in an unexpected way. Try again later.",
        ) from error


def _match(entry: dict[str, Any]) -> AddressMatch:
    coordinates = entry["coordinates"]
    return AddressMatch(
        address=str(entry["matchedAddress"]),
        lon=float(coordinates["x"]),
        lat=float(coordinates["y"]),
    )
