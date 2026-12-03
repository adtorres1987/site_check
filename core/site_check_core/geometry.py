"""Validación, reparación mínima y reproyección del polígono de entrada.

Política (decidida en PLAN.md): solo se reparan fallas que no cambian la forma
que dibujó el usuario (puntos repetidos, orientación de anillos). Las
auto-intersecciones y cualquier otra geometría inválida se rechazan con
`InvalidGeometryError`, indicando el motivo y la ubicación.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import numpy as np
import shapely
from numpy.typing import NDArray
from pyproj import CRS, Transformer
from pyproj.exceptions import CRSError
from shapely.errors import GEOSException
from shapely.geometry import MultiPolygon, Polygon, shape
from shapely.geometry.base import BaseGeometry

from site_check_core.errors import InvalidGeometryError
from site_check_core.settings import AREA_CRS, WEB_CRS

SiteGeometry = Polygon | MultiPolygon
"""Geometría de un terreno ya validada."""


@dataclass(frozen=True)
class SiteInput:
    """Un polígono de entrada junto con el CRS en el que viene.

    Attributes:
        geometry: Geometría tal como llegó, sin validar.
        crs: CRS de la geometría (p. ej. "EPSG:4326").
    """

    geometry: BaseGeometry
    crs: str


def parse_geojson(data: Mapping[str, Any]) -> SiteInput:
    """Lee un polígono desde GeoJSON.

    Acepta una geometría, un `Feature` o un `FeatureCollection` con una sola
    entidad. Si trae el miembro `crs` (GeoJSON 2008) se respeta; si no, se
    asume EPSG:4326 como dice el RFC 7946.

    Raises:
        InvalidGeometryError: Si el GeoJSON no se puede leer o trae varias entidades.
    """
    geometry_data = _single_geometry(data)
    try:
        geometry = shape(dict(geometry_data))
    except (AttributeError, GEOSException, KeyError, TypeError, ValueError) as error:
        raise InvalidGeometryError(f"unreadable GeoJSON geometry: {error}") from error
    return SiteInput(geometry=geometry, crs=_geojson_crs(data))


def prepare_site_geometry(geometry: BaseGeometry, source_crs: str) -> SiteGeometry:
    """Valida un polígono, aplica reparaciones mínimas y lo pasa a `AREA_CRS`.

    Args:
        geometry: Polígono o multipolígono de entrada.
        source_crs: CRS de `geometry`.

    Returns:
        La geometría válida, en EPSG:3310, con anillos exteriores antihorarios.

    Raises:
        InvalidGeometryError: Si está vacía, no es poligonal, es inválida, no
            tiene área o su CRS no existe.
    """
    polygon = _require_polygon(geometry)
    polygon = _repair_harmless_issues(polygon)
    _require_valid(polygon)
    projected = _reproject(polygon, source_crs, AREA_CRS)
    _require_valid(projected)
    if projected.area <= 0:
        raise InvalidGeometryError("polygon has no area")
    return projected


def _single_geometry(data: Mapping[str, Any]) -> Mapping[str, Any]:
    kind = data.get("type")
    if kind == "FeatureCollection":
        features = data.get("features") or []
        if len(features) != 1:
            raise InvalidGeometryError(f"expected exactly one feature, got {len(features)}")
        return _single_geometry(features[0])
    if kind == "Feature":
        return data.get("geometry") or {}
    return data


def _geojson_crs(data: Mapping[str, Any]) -> str:
    name = data.get("crs", {}).get("properties", {}).get("name")
    return _normalize_crs(name) if name else WEB_CRS


def _normalize_crs(crs: str) -> str:
    try:
        authority = CRS.from_user_input(crs).to_authority()
    except CRSError as error:
        raise InvalidGeometryError(f"unknown CRS '{crs}'") from error
    return f"{authority[0]}:{authority[1]}" if authority else crs


def _require_polygon(geometry: BaseGeometry) -> SiteGeometry:
    if geometry.is_empty:
        raise InvalidGeometryError("geometry is empty")
    if not isinstance(geometry, Polygon | MultiPolygon):
        raise InvalidGeometryError(f"expected a Polygon or MultiPolygon, got {geometry.geom_type}")
    return geometry


def _repair_harmless_issues(polygon: SiteGeometry) -> SiteGeometry:
    deduplicated = shapely.remove_repeated_points(polygon)
    oriented: SiteGeometry = shapely.orient_polygons(deduplicated, exterior_cw=False)
    return oriented


def _require_valid(polygon: SiteGeometry) -> None:
    if not polygon.is_valid:
        raise InvalidGeometryError(shapely.is_valid_reason(polygon))


def _reproject(polygon: SiteGeometry, source_crs: str, target_crs: str) -> SiteGeometry:
    transformer = _transformer(source_crs, target_crs)

    def project(coords: NDArray[np.float64]) -> NDArray[np.float64]:
        x, y = transformer.transform(coords[:, 0], coords[:, 1])
        return np.column_stack((x, y))

    projected: SiteGeometry = shapely.transform(polygon, project)
    return projected


@lru_cache(maxsize=16)
def _transformer(source_crs: str, target_crs: str) -> Transformer:
    try:
        return Transformer.from_crs(source_crs, target_crs, always_xy=True)
    except CRSError as error:
        raise InvalidGeometryError(f"unknown CRS '{source_crs}'") from error
