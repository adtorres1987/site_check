"""Access to the reference layers, behind an interface.

`ReferenceLayerSource` is the contract the analysis uses. In the MVP it is met by
`GeoPackageLayerSource` (local files); in Phase 3 a PostGIS source will meet it,
without changing the `overlay` logic.
"""

from dataclasses import dataclass
from typing import Any, Protocol

import shapely
from pyogrio import raw
from pyogrio.errors import DataLayerError, DataSourceError, FieldError
from shapely.geometry.base import BaseGeometry

from site_check_core.errors import LayerUnavailableError
from site_check_core.layers import LayerInfo, LayerRegistry
from site_check_core.settings import AREA_CRS

_READ_ERRORS = (DataLayerError, DataSourceError, FieldError, OSError)


@dataclass(frozen=True)
class HazardZone:
    """A zone of a hazard layer.

    Attributes:
        hazard_class: Class of the zone (e.g. "Very High" or "AE").
        geometry: Geometry in `AREA_CRS`.
    """

    hazard_class: str
    geometry: BaseGeometry


class ReferenceLayerSource(Protocol):
    """Contract for reading reference layers in `AREA_CRS`."""

    def region_boundary(self) -> BaseGeometry:
        """Return the boundary of the supported region.

        Raises:
            LayerUnavailableError: If it cannot be read.
        """
        ...

    def zones_intersecting(self, layer: LayerInfo, area: BaseGeometry) -> list[HazardZone]:
        """Return the zones of `layer` that intersect `area`.

        Raises:
            LayerUnavailableError: If the layer cannot be read.
        """
        ...


class GeoPackageLayerSource:
    """Read layers from local GeoPackages registered in the manifest."""

    def __init__(self, registry: LayerRegistry) -> None:
        """Create the source.

        Args:
            registry: Layer registry (paths, layer name, CRS, class field).
        """
        self._registry = registry
        self._region: BaseGeometry | None = None

    def region_boundary(self) -> BaseGeometry:
        """Merge every geometry of the region boundary layer.

        It is read once per source: the boundary does not change between requests.
        """
        if self._region is None:
            geometries, _ = _read_layer(self._registry.region_layer(), columns=[])
            self._region = shapely.union_all(geometries)
        return self._region

    def zones_intersecting(self, layer: LayerInfo, area: BaseGeometry) -> list[HazardZone]:
        """Read by bounding box and filter with an exact intersection."""
        geometries, fields = _read_layer(layer, columns=[layer.class_field], bbox=area.bounds)
        shapely.prepare(area)
        return [
            HazardZone(hazard_class=str(hazard_class), geometry=geometry)
            for geometry, hazard_class in zip(geometries, fields[0], strict=True)
            if area.intersects(geometry)
        ]


def _read_layer(
    layer: LayerInfo, columns: list[str], bbox: tuple[float, ...] | None = None
) -> tuple[Any, list[Any]]:
    if layer.crs != AREA_CRS:
        raise LayerUnavailableError(layer.layer_id, f"stored in {layer.crs}, expected {AREA_CRS}")
    try:
        meta, _, wkb, field_data = raw.read(
            str(layer.path), layer=layer.layer_name, columns=columns, bbox=bbox
        )
    except _READ_ERRORS as error:
        raise LayerUnavailableError(layer.layer_id, str(error)) from error
    missing = set(columns) - set(meta["fields"])
    if missing:
        raise LayerUnavailableError(layer.layer_id, f"missing fields {sorted(missing)}")
    return shapely.from_wkb(wkb), list(field_data)
