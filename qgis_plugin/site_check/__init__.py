"""Site Check QGIS plugin: it registers the Processing provider.

The packaged plugin includes a copy of `site_check_core` in `libs/`; it is
added to `sys.path` so the core imports its modules absolutely.
"""

import sys
from pathlib import Path
from typing import Any

_LIBS_DIR = Path(__file__).resolve().parent / "libs"
_CORE_PACKAGE = "site_check_core"


def _forget_loaded_core() -> None:
    """Drop an older copy of the core from memory.

    QGIS only unloads the `site_check.*` modules when it reinstalls or reloads the
    plugin; without this, the new plugin version would use the old core.
    """
    stale = [name for name in sys.modules if name.split(".")[0] == _CORE_PACKAGE]
    for name in stale:
        del sys.modules[name]


if _LIBS_DIR.is_dir():
    _forget_loaded_core()
    if str(_LIBS_DIR) not in sys.path:
        sys.path.insert(0, str(_LIBS_DIR))


def classFactory(iface: Any) -> Any:  # noqa: N802 (name required by QGIS)
    """Entry point that QGIS calls when it loads the plugin."""
    from site_check.plugin import SiteCheckPlugin  # noqa: PLC0415 (después de ajustar sys.path)

    return SiteCheckPlugin()
