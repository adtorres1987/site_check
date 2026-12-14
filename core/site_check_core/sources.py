"""Acceso a las capas de referencia, detrás de una interfaz.

`ReferenceLayerSource` es el contrato que usa el análisis. En el MVP lo cumple
`GeoPackageLayerSource` (archivos locales); en la Fase 3 lo cumplirá una fuente
PostGIS, sin cambiar la lógica de `overlay`.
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
    """Una zona de una capa de riesgo.

    Attributes:
        hazard_class: Clase de la zona (p. ej. "Very High" o "AE").
        geometry: Geometría en `AREA_CRS`.
    """

    hazard_class: str
    geometry: BaseGeometry


class ReferenceLayerSource(Protocol):
    """Contrato para leer capas de referencia en `AREA_CRS`."""

    def region_boundary(self) -> BaseGeometry:
        """Devuelve el límite de la región soportada.

        Raises:
            LayerUnavailableError: Si no se puede leer.
        """
        ...

    def zones_intersecting(self, layer: LayerInfo, area: BaseGeometry) -> list[HazardZone]:
        """Devuelve las zonas de `layer` que intersecan `area`.

        Raises:
            LayerUnavailableError: Si la capa no se puede leer.
        """
        ...


class GeoPackageLayerSource:
    """Lee capas de GeoPackages locales registrados en el manifiesto."""

    def __init__(self, registry: LayerRegistry) -> None:
        """Crea la fuente.

        Args:
            registry: Registro de capas (rutas, nombre de capa, CRS, campo de clase).
        """
        self._registry = registry
        self._region: BaseGeometry | None = None

    def region_boundary(self) -> BaseGeometry:
        """Une todas las geometrías de la capa de límite de región.

        Se lee una sola vez por fuente: el límite no cambia entre peticiones.
        """
        if self._region is None:
            geometries, _ = _read_layer(self._registry.region_layer(), columns=[])
            self._region = shapely.union_all(geometries)
        return self._region

    def zones_intersecting(self, layer: LayerInfo, area: BaseGeometry) -> list[HazardZone]:
        """Lee por rectángulo envolvente y filtra con una intersección exacta."""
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
