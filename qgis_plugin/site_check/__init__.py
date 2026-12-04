"""Plugin de QGIS de Site Check: registra el proveedor de Processing.

El paquete empaquetado incluye una copia de `site_check_core` en `libs/`; se
agrega a `sys.path` para que el núcleo importe sus módulos de forma absoluta.
"""

import sys
from pathlib import Path
from typing import Any

_LIBS_DIR = Path(__file__).resolve().parent / "libs"
_CORE_PACKAGE = "site_check_core"


def _forget_loaded_core() -> None:
    """Quita de memoria una copia anterior del núcleo.

    QGIS solo descarga los módulos `site_check.*` al reinstalar o recargar el
    plugin; sin esto, la versión nueva del plugin usaría el núcleo viejo.
    """
    stale = [name for name in sys.modules if name.split(".")[0] == _CORE_PACKAGE]
    for name in stale:
        del sys.modules[name]


if _LIBS_DIR.is_dir():
    _forget_loaded_core()
    if str(_LIBS_DIR) not in sys.path:
        sys.path.insert(0, str(_LIBS_DIR))


def classFactory(iface: Any) -> Any:  # noqa: N802 (nombre exigido por QGIS)
    """Punto de entrada que QGIS llama al cargar el plugin."""
    from site_check.plugin import SiteCheckPlugin  # noqa: PLC0415 (después de ajustar sys.path)

    return SiteCheckPlugin()
