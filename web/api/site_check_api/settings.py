"""Configuración de la API, leída de variables de entorno."""

import os
from collections.abc import Mapping
from dataclasses import dataclass

QGIS_SERVER_URL_ENV = "SITE_CHECK_QGIS_SERVER_URL"
ALLOWED_ORIGINS_ENV = "SITE_CHECK_ALLOWED_ORIGINS"
"""Orígenes permitidos por CORS, separados por comas."""

DEFAULT_QGIS_SERVER_URL = "http://localhost:8089/ows/"
"""El QGIS Server de `docker-compose.yml` visto desde la máquina local."""
DEFAULT_ALLOWED_ORIGINS = ("http://localhost:3000",)
"""El servidor de desarrollo de Next.js."""

QGIS_SERVER_TIMEOUT_S = 30.0
"""Espera máxima a QGIS Server; un terreno típico tarda menos de 1 s."""

GEOCODER_URL_ENV = "SITE_CHECK_GEOCODER_URL"
DEFAULT_GEOCODER_URL = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"
"""Census Geocoder de EE. UU.: gratis y sin clave, sin CORS (por eso lo llama la API)."""
GEOCODER_BENCHMARK = "Public_AR_Current"
"""Versión de las direcciones del Census: la más reciente."""
GEOCODER_TIMEOUT_S = 10.0
"""Espera máxima al geocodificador; suele responder en menos de 1 s."""
MAX_ADDRESS_CHARS = 200
"""Una dirección en una línea cabe de sobra; más es un error o un abuso."""
MAX_GEOCODE_MATCHES = 5


@dataclass(frozen=True)
class ApiSettings:
    """Configuración de la API.

    Attributes:
        qgis_server_url: URL `/ows/` de QGIS Server.
        allowed_origins: Orígenes que pueden llamar a la API desde el navegador.
        geocoder_url: URL `locations/onelineaddress` del Census Geocoder.
    """

    qgis_server_url: str
    allowed_origins: tuple[str, ...]
    geocoder_url: str = DEFAULT_GEOCODER_URL


def settings_from_env(env: Mapping[str, str] = os.environ) -> ApiSettings:
    """Lee la configuración del entorno, con valores por defecto para desarrollo local.

    Args:
        env: Variables de entorno.

    Returns:
        La configuración de la API.
    """
    origins = env.get(ALLOWED_ORIGINS_ENV)
    return ApiSettings(
        qgis_server_url=env.get(QGIS_SERVER_URL_ENV, DEFAULT_QGIS_SERVER_URL),
        allowed_origins=_split_origins(origins) if origins else DEFAULT_ALLOWED_ORIGINS,
        geocoder_url=env.get(GEOCODER_URL_ENV, DEFAULT_GEOCODER_URL),
    )


def _split_origins(value: str) -> tuple[str, ...]:
    return tuple(origin.strip() for origin in value.split(",") if origin.strip())
