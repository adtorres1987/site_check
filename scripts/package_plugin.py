"""Package the QGIS plugin as an installable zip.

Usage:
    python scripts/package_plugin.py

Copies the plugin (`qgis_plugin/site_check/`) and the core (`core/site_check_core/`)
into `site_check/libs/`, without compiled files, and writes
`dist/site_check-<version>.zip`. Install it in QGIS with
Plugins → Manage and Install Plugins → Install from ZIP.
The plugin uses shapely, pyproj and pyogrio from the Python that ships with QGIS.
"""

import configparser
import logging
import zipfile
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger("package_plugin")

REPO_DIR = Path(__file__).resolve().parents[1]
LIBS_DIR_NAME = "libs"
METADATA_FILE_NAME = "metadata.txt"
METADATA_SECTION = "general"
EXCLUDED_DIR_NAMES = frozenset({"__pycache__"})
EXCLUDED_SUFFIXES = frozenset({".pyc", ".pyo"})


@dataclass(frozen=True)
class PluginPackage:
    """Source and destination folders of the package."""

    plugin_dir: Path
    core_dir: Path
    output_dir: Path


DEFAULT_PACKAGE = PluginPackage(
    plugin_dir=REPO_DIR / "qgis_plugin" / "site_check",
    core_dir=REPO_DIR / "core" / "site_check_core",
    output_dir=REPO_DIR / "dist",
)


def plugin_version(metadata_path: Path) -> str:
    """Read the version from `metadata.txt`.

    Raises:
        ValueError: If the file does not declare `version`.
    """
    parser = configparser.ConfigParser()
    parser.read(metadata_path, encoding="utf-8")
    version = parser.get(METADATA_SECTION, "version", fallback="").strip()
    if not version:
        raise ValueError(f"{metadata_path} does not declare a version")
    return version


def validate_metadata(metadata_path: Path) -> None:
    """Read each key of `metadata.txt` the way QGIS does (ConfigParser with interpolation).

    QGIS silently skips at startup a plugin whose `name`, `description` or
    `version` cannot be read; a stray "%" is enough for that.

    Raises:
        ValueError: If a key cannot be read.
    """
    parser = configparser.ConfigParser()
    parser.read(metadata_path, encoding="utf-8")
    for key in parser.options(METADATA_SECTION):
        try:
            parser.get(METADATA_SECTION, key)
        except configparser.Error as error:
            raise ValueError(f"{metadata_path}: QGIS cannot read '{key}': {error}") from error


def build_plugin_zip(package: PluginPackage) -> Path:
    """Write the plugin zip with the core in `libs/` and return its path.

    Raises:
        ValueError: If `metadata.txt` cannot be read the way QGIS reads it.
    """
    plugin_name = package.plugin_dir.name
    validate_metadata(package.plugin_dir / METADATA_FILE_NAME)
    version = plugin_version(package.plugin_dir / METADATA_FILE_NAME)
    package.output_dir.mkdir(parents=True, exist_ok=True)
    archive_path = package.output_dir / f"{plugin_name}-{version}.zip"
    core_prefix = Path(plugin_name) / LIBS_DIR_NAME / package.core_dir.name
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        _add_tree(archive, package.plugin_dir, Path(plugin_name))
        _add_tree(archive, package.core_dir, core_prefix)
    return archive_path


def _add_tree(archive: zipfile.ZipFile, source: Path, prefix: Path) -> None:
    for path in sorted(source.rglob("*")):
        if path.is_file() and _is_packaged(path.relative_to(source)):
            archive.write(path, (prefix / path.relative_to(source)).as_posix())


def _is_packaged(relative: Path) -> bool:
    excluded_dir = any(part in EXCLUDED_DIR_NAMES for part in relative.parts)
    return not excluded_dir and relative.suffix not in EXCLUDED_SUFFIXES


def main() -> None:
    """Package the plugin with the repository paths."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    archive = build_plugin_zip(DEFAULT_PACKAGE)
    logger.info("Plugin packaged: %s", archive)


if __name__ == "__main__":
    main()
