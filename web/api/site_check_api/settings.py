"""API settings, read from environment variables."""

import os
from collections.abc import Mapping
from dataclasses import dataclass

QGIS_SERVER_URL_ENV = "SITE_CHECK_QGIS_SERVER_URL"
ALLOWED_ORIGINS_ENV = "SITE_CHECK_ALLOWED_ORIGINS"
"""Origins allowed by CORS, comma-separated."""

DEFAULT_QGIS_SERVER_URL = "http://localhost:8089/ows/"
"""The QGIS Server of `docker-compose.yml` as seen from the local machine."""
DEFAULT_ALLOWED_ORIGINS = ("http://localhost:3000",)
"""The Next.js development server."""

QGIS_SERVER_TIMEOUT_S = 30.0
"""Longest wait for QGIS Server; a typical site takes under 1 s."""

GEOCODER_URL_ENV = "SITE_CHECK_GEOCODER_URL"
DEFAULT_GEOCODER_URL = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"
"""U.S. Census Geocoder: free, no key, no CORS (that is why the API calls it)."""
GEOCODER_BENCHMARK = "Public_AR_Current"
"""Version of the Census addresses: the most recent one."""
GEOCODER_TIMEOUT_S = 10.0
"""Longest wait for the geocoder; it usually answers in under 1 s."""
MAX_ADDRESS_CHARS = 200
"""A one-line address fits easily; more is a mistake or abuse."""
MAX_GEOCODE_MATCHES = 5


@dataclass(frozen=True)
class ApiSettings:
    """API settings.

    Attributes:
        qgis_server_url: QGIS Server `/ows/` URL.
        allowed_origins: Origins that may call the API from the browser.
        geocoder_url: Census Geocoder `locations/onelineaddress` URL.
    """

    qgis_server_url: str
    allowed_origins: tuple[str, ...]
    geocoder_url: str = DEFAULT_GEOCODER_URL


def settings_from_env(env: Mapping[str, str] = os.environ) -> ApiSettings:
    """Read the settings from the environment, with defaults for local development.

    Args:
        env: Environment variables.

    Returns:
        The API settings.
    """
    origins = env.get(ALLOWED_ORIGINS_ENV)
    return ApiSettings(
        qgis_server_url=env.get(QGIS_SERVER_URL_ENV, DEFAULT_QGIS_SERVER_URL),
        allowed_origins=_split_origins(origins) if origins else DEFAULT_ALLOWED_ORIGINS,
        geocoder_url=env.get(GEOCODER_URL_ENV, DEFAULT_GEOCODER_URL),
    )


def _split_origins(value: str) -> tuple[str, ...]:
    return tuple(origin.strip() for origin in value.split(",") if origin.strip())
