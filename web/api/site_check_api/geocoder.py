"""Buscador de direcciones: el Census Geocoder de EE. UU., consultado desde la API.

El Census Geocoder no acepta llamadas desde el navegador (no tiene CORS), así que
la web le pregunta a la API. Es gratis y sin clave, y solo entiende direcciones
con calle ("123 Main St, Fontana, CA"), no nombres de lugares.

La dirección que escribe el usuario no se guarda ni se registra: ante un fallo,
el log lleva solo el estado HTTP del geocodificador.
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
    """Una dirección encontrada, con su posición en EPSG:4326."""

    address: str
    lon: float
    lat: float


def check_address(address: str) -> str:
    """Quita los espacios de los extremos y comprueba que haya algo que buscar.

    Raises:
        ApiError: 400 si está vacía o pasa de `MAX_ADDRESS_CHARS` caracteres.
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
    """Cliente del endpoint `locations/onelineaddress` del Census Geocoder."""

    def __init__(self, http: httpx.AsyncClient, url: str) -> None:
        """Crea el cliente.

        Args:
            http: Cliente HTTP compartido (con su timeout).
            url: URL de `locations/onelineaddress`.
        """
        self._http = http
        self._url = url

    async def search(self, address: str) -> list[AddressMatch]:
        """Busca una dirección.

        Returns:
            Hasta `MAX_GEOCODE_MATCHES` coincidencias, en el orden del Census; vacía si no hay.

        Raises:
            ApiError: 503 si el geocodificador no responde, 502 si responde algo inesperado.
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
