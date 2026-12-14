"""Registro de capas de referencia, leído de `manifest.json`.

El manifiesto lo escribe la ingesta (`scripts/fetch_reference.py`). Aquí solo
se lee y se valida, para que el análisis y el reporte conozcan la fuente, la
fecha, el estado legal y el campo de clase de cada capa.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from site_check_core.errors import LayerUnavailableError

SUPPORTED_MANIFEST_VERSION = 1
REGION_LAYER_ID = "region_boundary"
"""Capa con el límite de la región; no es una capa de riesgo."""
CITY_LAYER_ID = "city_limits"
"""Capa opcional con las ciudades; nombra la ciudad del terreno, no es una capa de riesgo."""
UNINCORPORATED_CITY = "Unincorporated"
"""Valor de la clase de `CITY_LAYER_ID` fuera de toda ciudad (así lo escribe CDTFA)."""
_NON_HAZARD_LAYER_IDS = frozenset({REGION_LAYER_ID, CITY_LAYER_ID})

_MANIFEST_LAYER_ID = "manifest"


@dataclass(frozen=True)
class LayerInfo:
    """Metadatos de una capa de referencia.

    Attributes:
        layer_id: Identificador estable de la capa.
        title: Nombre legible para el reporte.
        publisher: Organismo que publica el dato.
        source_url: URL del servicio de donde se descargó.
        info_url: Página oficial con la descripción del dato.
        status: Estado legal ("adopted", "recommended", "effective"...).
        notes: Aviso que acompaña al dato en el reporte.
        class_field: Campo con la clase de riesgo (vacío en el límite de región).
        path: Ruta del archivo de datos.
        layer_name: Nombre de la capa dentro del archivo.
        crs: CRS en el que está guardada la capa.
        feature_count: Número de entidades guardadas.
        downloaded_at: Fecha y hora de la descarga.
    """

    layer_id: str
    title: str
    publisher: str
    source_url: str
    info_url: str
    status: str
    notes: str
    class_field: str
    path: Path
    layer_name: str
    crs: str
    feature_count: int
    downloaded_at: datetime


@dataclass(frozen=True)
class LayerRegistry:
    """Todas las capas de un manifiesto, en el orden en que aparecen."""

    region_name: str
    layers: tuple[LayerInfo, ...]

    def get(self, layer_id: str) -> LayerInfo:
        """Devuelve la capa con ese id.

        Raises:
            LayerUnavailableError: Si el manifiesto no la registra.
        """
        for layer in self.layers:
            if layer.layer_id == layer_id:
                return layer
        raise LayerUnavailableError(layer_id, "not registered in the manifest")

    def region_layer(self) -> LayerInfo:
        """Devuelve la capa con el límite de la región.

        Raises:
            LayerUnavailableError: Si el manifiesto no la registra.
        """
        return self.get(REGION_LAYER_ID)

    def city_layer(self) -> LayerInfo | None:
        """Devuelve la capa de ciudades, o `None` si el manifiesto no la registra."""
        return next((layer for layer in self.layers if layer.layer_id == CITY_LAYER_ID), None)

    def hazard_layers(self) -> tuple[LayerInfo, ...]:
        """Devuelve las capas de riesgo (todas menos el límite de la región y las ciudades)."""
        return tuple(layer for layer in self.layers if layer.layer_id not in _NON_HAZARD_LAYER_IDS)


def load_manifest(path: Path) -> LayerRegistry:
    """Lee y valida un `manifest.json`.

    Args:
        path: Ruta del manifiesto. Las rutas de los datos son relativas a su carpeta.

    Returns:
        El registro de capas.

    Raises:
        LayerUnavailableError: Si el archivo no existe, no es JSON válido, le
            falta un campo o su versión no está soportada.
    """
    raw = _read_json(path)
    version = raw.get("manifest_version")
    if version != SUPPORTED_MANIFEST_VERSION:
        raise LayerUnavailableError(_MANIFEST_LAYER_ID, f"unsupported manifest version {version}")
    try:
        layers = tuple(
            _parse_layer(layer_id, entry, path.parent) for layer_id, entry in raw["layers"].items()
        )
        return LayerRegistry(region_name=raw["region"], layers=layers)
    except KeyError as error:
        raise LayerUnavailableError(_MANIFEST_LAYER_ID, f"missing field {error}") from error


def _read_json(path: Path) -> dict[str, Any]:
    try:
        content: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise LayerUnavailableError(_MANIFEST_LAYER_ID, f"{path} not found") from error
    except json.JSONDecodeError as error:
        raise LayerUnavailableError(_MANIFEST_LAYER_ID, f"malformed JSON: {error}") from error
    return content


def _parse_layer(layer_id: str, entry: dict[str, Any], data_dir: Path) -> LayerInfo:
    return LayerInfo(
        layer_id=layer_id,
        title=entry["title"],
        publisher=entry["publisher"],
        source_url=entry["source_url"],
        info_url=entry["info_url"],
        status=entry["status"],
        notes=entry["notes"],
        class_field=entry["class_field"],
        path=data_dir / entry["file"],
        layer_name=entry["layer_name"],
        crs=entry["crs"],
        feature_count=int(entry["feature_count"]),
        downloaded_at=datetime.fromisoformat(entry["downloaded_at"]),
    )
