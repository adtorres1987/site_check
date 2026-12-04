import zipfile
from pathlib import Path

import pytest

from package_plugin import PluginPackage, build_plugin_zip, plugin_version

REPO = Path(__file__).resolve().parents[2]


def _fake_plugin(root: Path) -> PluginPackage:
    plugin = root / "qgis_plugin" / "site_check"
    (plugin / "__pycache__").mkdir(parents=True)
    (plugin / "__init__.py").write_text("")
    (plugin / "metadata.txt").write_text("[general]\nname=Site Check\nversion=1.2.3\n")
    (plugin / "__pycache__" / "plugin.cpython-312.pyc").write_bytes(b"x")
    core = root / "core" / "site_check_core"
    (core / "__pycache__").mkdir(parents=True)
    (core / "__init__.py").write_text("")
    (core / "overlay.py").write_text("")
    (core / "py.typed").write_text("")
    (core / "__pycache__" / "overlay.cpython-312.pyc").write_bytes(b"x")
    return PluginPackage(plugin_dir=plugin, core_dir=core, output_dir=root / "dist")


def test_version_is_read_from_metadata(tmp_path: Path) -> None:
    package = _fake_plugin(tmp_path)

    assert plugin_version(package.plugin_dir / "metadata.txt") == "1.2.3"


def test_zip_is_named_after_the_plugin_and_version(tmp_path: Path) -> None:
    archive = build_plugin_zip(_fake_plugin(tmp_path))

    assert archive == tmp_path / "dist" / "site_check-1.2.3.zip"


def test_zip_contains_the_plugin_and_a_copy_of_the_core(tmp_path: Path) -> None:
    names = set(zipfile.ZipFile(build_plugin_zip(_fake_plugin(tmp_path))).namelist())

    assert {
        "site_check/__init__.py",
        "site_check/metadata.txt",
        "site_check/libs/site_check_core/__init__.py",
        "site_check/libs/site_check_core/overlay.py",
        "site_check/libs/site_check_core/py.typed",
    } <= names


def test_zip_leaves_out_compiled_files(tmp_path: Path) -> None:
    names = zipfile.ZipFile(build_plugin_zip(_fake_plugin(tmp_path))).namelist()

    assert not [name for name in names if "__pycache__" in name or name.endswith(".pyc")]


def test_missing_version_is_an_error(tmp_path: Path) -> None:
    metadata = tmp_path / "metadata.txt"
    metadata.write_text("[general]\nname=Site Check\n")

    with pytest.raises(ValueError, match="version"):
        plugin_version(metadata)


def test_real_plugin_has_a_version() -> None:
    assert plugin_version(REPO / "qgis_plugin" / "site_check" / "metadata.txt")
