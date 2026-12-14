"""Registry of reference layers, read from `manifest.json`.

The manifest is written by the ingestion (`scripts/fetch_reference.py`). Here it is
only read and validated, so the analysis and the report know the source, the
date, the legal status and the class field of each layer.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from site_check_core.errors import LayerUnavailableError

SUPPORTED_MANIFEST_VERSION = 1
REGION_LAYER_ID = "region_boundary"
"""Layer with the region boundary; it is not a hazard layer."""
CITY_LAYER_ID = "city_limits"
"""Optional layer with the cities; it names the site's city and is not a hazard layer."""
UNINCORPORATED_CITY = "Unincorporated"
"""Class value of `CITY_LAYER_ID` outside every city (as CDTFA writes it)."""
_NON_HAZARD_LAYER_IDS = frozenset({REGION_LAYER_ID, CITY_LAYER_ID})

_MANIFEST_LAYER_ID = "manifest"


@dataclass(frozen=True)
class LayerInfo:
    """Metadata of a reference layer.

    Attributes:
        layer_id: Stable layer id.
        title: Readable name for the report.
        publisher: Agency that publishes the data.
        source_url: URL of the service it was downloaded from.
        info_url: Official page that describes the data.
        status: Estado legal ("adopted", "recommended", "effective"...).
        notes: Notice that goes with the data in the report.
        class_field: Field with the hazard class (empty for the region boundary).
        path: Path of the data file.
        layer_name: Name of the layer inside the file.
        crs: CRS the layer is stored in.
        feature_count: Number of stored features.
        downloaded_at: Date and time of the download.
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
    """Every layer of a manifest, in the order they appear."""

    region_name: str
    layers: tuple[LayerInfo, ...]

    def get(self, layer_id: str) -> LayerInfo:
        """Return the layer with that id.

        Raises:
            LayerUnavailableError: If the manifest does not register it.
        """
        for layer in self.layers:
            if layer.layer_id == layer_id:
                return layer
        raise LayerUnavailableError(layer_id, "not registered in the manifest")

    def region_layer(self) -> LayerInfo:
        """Return the layer with the region boundary.

        Raises:
            LayerUnavailableError: If the manifest does not register it.
        """
        return self.get(REGION_LAYER_ID)

    def city_layer(self) -> LayerInfo | None:
        """Return the city layer, or `None` if the manifest does not register it."""
        return next((layer for layer in self.layers if layer.layer_id == CITY_LAYER_ID), None)

    def hazard_layers(self) -> tuple[LayerInfo, ...]:
        """Return the hazard layers (all but the region boundary and the cities)."""
        return tuple(layer for layer in self.layers if layer.layer_id not in _NON_HAZARD_LAYER_IDS)


def load_manifest(path: Path) -> LayerRegistry:
    """Read and validate a `manifest.json`.

    Args:
        path: Path of the manifest. Data paths are relative to its folder.

    Returns:
        The layer registry.

    Raises:
        LayerUnavailableError: If the file does not exist, is not valid JSON, lacks
            a field or its version is not supported.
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
