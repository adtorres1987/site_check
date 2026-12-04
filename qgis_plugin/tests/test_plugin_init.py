import sys
import types
from collections.abc import Iterator

import pytest

import site_check

CORE = "site_check_core"


@pytest.fixture
def restore_core_modules() -> Iterator[None]:
    saved = {name: module for name, module in sys.modules.items() if name.split(".")[0] == CORE}
    yield
    for name in [name for name in sys.modules if name.split(".")[0] == CORE]:
        del sys.modules[name]
    sys.modules.update(saved)


@pytest.mark.usefixtures("restore_core_modules")
def test_reinstall_forgets_the_core_left_by_the_old_version() -> None:
    # Bug: al reinstalar, QGIS solo descarga `site_check.*` y el plugin nuevo
    # importaba el `site_check_core.report` viejo (ImportError: SiteReport).
    sys.modules[CORE] = types.ModuleType(CORE)
    sys.modules[f"{CORE}.report"] = types.ModuleType(f"{CORE}.report")

    site_check._forget_loaded_core()

    assert not [name for name in sys.modules if name.split(".")[0] == CORE]


@pytest.mark.usefixtures("restore_core_modules")
def test_other_packages_are_left_alone() -> None:
    sys.modules["site_check_core_extra"] = types.ModuleType("site_check_core_extra")
    try:
        site_check._forget_loaded_core()

        assert "site_check_core_extra" in sys.modules
    finally:
        del sys.modules["site_check_core_extra"]
