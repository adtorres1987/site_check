"""Empaqueta el plugin de QGIS en un zip instalable.

Uso:
    python scripts/package_plugin.py

Copia el plugin (`qgis_plugin/site_check/`) y el núcleo (`core/site_check_core/`)
dentro de `site_check/libs/`, sin archivos compilados, y escribe
`dist/site_check-<versión>.zip`. Se instala en QGIS con
Complementos → Administrar e instalar complementos → Instalar a partir de ZIP.
El plugin usa shapely, pyproj y pyogrio del Python incluido en QGIS.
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
    """Carpetas de origen y destino del paquete."""

    plugin_dir: Path
    core_dir: Path
    output_dir: Path


DEFAULT_PACKAGE = PluginPackage(
    plugin_dir=REPO_DIR / "qgis_plugin" / "site_check",
    core_dir=REPO_DIR / "core" / "site_check_core",
    output_dir=REPO_DIR / "dist",
)


def plugin_version(metadata_path: Path) -> str:
    """Lee la versión de `metadata.txt`.

    Raises:
        ValueError: Si el archivo no declara `version`.
    """
    parser = configparser.ConfigParser()
    parser.read(metadata_path, encoding="utf-8")
    version = parser.get(METADATA_SECTION, "version", fallback="").strip()
    if not version:
        raise ValueError(f"{metadata_path} does not declare a version")
    return version


def build_plugin_zip(package: PluginPackage) -> Path:
    """Escribe el zip del plugin con el núcleo en `libs/` y devuelve su ruta."""
    plugin_name = package.plugin_dir.name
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
    """Empaqueta el plugin con las rutas del repositorio."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    archive = build_plugin_zip(DEFAULT_PACKAGE)
    logger.info("Plugin packaged: %s", archive)


if __name__ == "__main__":
    main()
