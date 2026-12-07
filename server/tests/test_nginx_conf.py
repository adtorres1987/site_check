"""La configuración de nginx de la imagen deja pasar lo que el servicio acepta."""

import re
from pathlib import Path

from site_check_server.handler import MAX_BODY_BYTES

NGINX_CONF = Path(__file__).resolve().parents[1] / "nginx" / "site-check.conf"
UNIT_BYTES = {"": 1, "k": 1024, "m": 1024**2}


def _client_max_body_bytes() -> int:
    match = re.search(r"^\s*client_max_body_size\s+(\d+)([km]?);", NGINX_CONF.read_text(), re.M)
    assert match, "client_max_body_size is missing"
    return int(match.group(1)) * UNIT_BYTES[match.group(2).lower()]


def test_nginx_lets_the_service_reject_large_bodies_with_json() -> None:
    # Si nginx cortara antes, el cliente recibiría su 413 en HTML, no el JSON del servicio.
    assert _client_max_body_bytes() > MAX_BODY_BYTES
