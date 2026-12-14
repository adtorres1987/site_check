"""Validación, reparación mínima y reproyección del polígono de entrada.

Política (decidida en PLAN.md): solo se reparan fallas que no cambian la forma
que dibujó el usuario (puntos repetidos, orientación de anillos). Las
auto-intersecciones y cualquier otra geometría inválida se rechazan con
`InvalidGeometryError`, indicando el motivo y la ubicación.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
import shapely
from pyproj import CRS
from pyproj.exceptions import CRSError
from shapely.errors import GEOSException
from shapely.geometry import MultiPolygon, Polygon, shape
from shapely.geometry.base import BaseGeometry

from site_check_core.errors import InvalidGeometryError
from site_check_core.projection import reproject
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
    projected = reproject(polygon, source_crs, AREA_CRS)
    _require_finite(projected, source_crs)
    _require_valid(projected)
    if projected.area <= 0:
        raise InvalidGeometryError("polygon has no area")
    return projected


def keep_polygonal(geometry: BaseGeometry) -> SiteGeometry | None:
    """Conserva solo la parte con área de una geometría.

    Recortar o reparar puede dejar líneas o puntos sueltos dentro de una
    `GeometryCollection`; aquí se descartan.

    Returns:
        Un `Polygon` o `MultiPolygon`, o `None` si no queda área.
    """
    if isinstance(geometry, Polygon | MultiPolygon):
        return None if geometry.is_empty else geometry
    parts = getattr(geometry, "geoms", ())
    polygons: list[Polygon] = []
    for part in parts:
        if isinstance(part, Polygon):
            polygons.append(part)
        elif isinstance(part, MultiPolygon):
            polygons.extend(part.geoms)
    if not polygons:
        return None
    return polygons[0] if len(polygons) == 1 else MultiPolygon(polygons)


def _single_geometry(data: Mapping[str, Any]) -> Mapping[str, Any]:
    kind = data.get("type")
    if kind == "FeatureCollection":
        features = data.get("features", [])
        if not isinstance(features, list):
            raise InvalidGeometryError("'features' must be a list")
        if len(features) != 1:
            raise InvalidGeometryError(f"expected exactly one feature, got {len(features)}")
        if not isinstance(features[0], Mapping):
            raise InvalidGeometryError("the feature must be a JSON object")
        return _single_geometry(features[0])
    if kind == "Feature":
        geometry = data.get("geometry")
        if not isinstance(geometry, Mapping):
            raise InvalidGeometryError("the feature has no geometry object")
        return geometry
    return data


def _geojson_crs(data: Mapping[str, Any]) -> str:
    if "crs" not in data:
        return WEB_CRS
    crs = data["crs"]
    properties = crs.get("properties") if isinstance(crs, Mapping) else None
    name = properties.get("name") if isinstance(properties, Mapping) else None
    if not isinstance(name, str) or not name:
        raise InvalidGeometryError(
            '\'crs\' must look like {"type": "name", "properties": {"name": "EPSG:2229"}}'
        )
    return _normalize_crs(name)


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


def _require_finite(polygon: SiteGeometry, source_crs: str) -> None:
    if not np.isfinite(shapely.get_coordinates(polygon)).all():
        raise InvalidGeometryError(
            f"the coordinates cannot be converted from {source_crs}; check that they are "
            "longitude, latitude (in that order) and that the CRS is right"
        )


def _require_valid(polygon: SiteGeometry) -> None:
    if not polygon.is_valid:
        raise InvalidGeometryError(shapely.is_valid_reason(polygon))
