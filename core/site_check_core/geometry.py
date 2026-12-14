"""Validation, minimal repair and reprojection of the input polygon.

Policy (decided in PLAN.md): only flaws that do not change the shape the user
drew are repaired (repeated points, ring orientation). Self-intersections
and any other invalid geometry are rejected with
`InvalidGeometryError`, giving the reason and the location.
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
"""A site geometry that has been validated."""


@dataclass(frozen=True)
class SiteInput:
    """An input polygon together with its CRS.

    Attributes:
        geometry: The geometry as it arrived, not validated.
        crs: CRS of the geometry (e.g. "EPSG:4326").
    """

    geometry: BaseGeometry
    crs: str


def parse_geojson(data: Mapping[str, Any]) -> SiteInput:
    """Read a polygon from GeoJSON.

    Accepts a geometry, a `Feature` or a `FeatureCollection` with a single
    feature. A `crs` member (GeoJSON 2008) is honored; without one,
    EPSG:4326 is assumed, as RFC 7946 says.

    Raises:
        InvalidGeometryError: If the GeoJSON cannot be read or has several features.
    """
    geometry_data = _single_geometry(data)
    try:
        geometry = shape(dict(geometry_data))
    except (AttributeError, GEOSException, KeyError, TypeError, ValueError) as error:
        raise InvalidGeometryError(f"unreadable GeoJSON geometry: {error}") from error
    return SiteInput(geometry=geometry, crs=_geojson_crs(data))


def prepare_site_geometry(geometry: BaseGeometry, source_crs: str) -> SiteGeometry:
    """Validate a polygon, apply minimal repairs and move it to `AREA_CRS`.

    Args:
        geometry: Input polygon or multipolygon.
        source_crs: CRS of `geometry`.

    Returns:
        The valid geometry, in EPSG:3310, with counter-clockwise exterior rings.

    Raises:
        InvalidGeometryError: If it is empty, not polygonal, invalid, has no
            area, or its CRS does not exist.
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
    """Keep only the part of a geometry that has area.

    Clipping or repairing can leave stray lines or points inside a
    `GeometryCollection`; they are dropped here.

    Returns:
        A `Polygon` or `MultiPolygon`, or `None` if no area is left.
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
