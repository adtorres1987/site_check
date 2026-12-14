"""Deterministic reprojection of geometries.

Datum policy: between WGS 84 and NAD83 the null shift is always used
(equivalent to "NAD83 to WGS 84 (1)", EPSG:1188). If PROJ is left to choose,
the transformation depends on the version of its database: PROJ 9.7 (QGIS 4)
picks "NAD83 to WGS 84 (54)" and PROJ 9.8 (pip) picks (1), ~12 cm
apart. Pinning it guarantees the same result in QGIS, the server and the web.
Those centimeters are far below the accuracy of the hazard maps.
"""

from functools import lru_cache

import numpy as np
import shapely
from numpy.typing import NDArray
from pyproj import CRS, Transformer
from pyproj.exceptions import CRSError
from shapely.geometry.base import BaseGeometry

from site_check_core.errors import InvalidGeometryError

_WGS84_GEOGRAPHIC = CRS.from_epsg(4326)
_NAD83_GEOGRAPHIC = CRS.from_epsg(4269)


def reproject[G: BaseGeometry](geometry: G, source_crs: str, target_crs: str) -> G:
    """Reproject a geometry with this module's fixed datum policy.

    Args:
        geometry: Geometry in `source_crs` (x = easting/longitude, y = northing/latitude).
        source_crs: Source CRS (e.g. "EPSG:4326").
        target_crs: Target CRS.

    Returns:
        The geometry in `target_crs`.

    Raises:
        InvalidGeometryError: If either CRS does not exist.
    """
    steps = _transformation_steps(source_crs, target_crs)

    def project(coords: NDArray[np.float64]) -> NDArray[np.float64]:
        x, y = coords[:, 0], coords[:, 1]
        for step in steps:
            x, y = step.transform(x, y)
        return np.column_stack((x, y))

    projected: G = shapely.transform(geometry, project)
    return projected


@lru_cache(maxsize=16)
def _transformation_steps(source_crs: str, target_crs: str) -> tuple[Transformer, ...]:
    source, target = _parse_crs(source_crs), _parse_crs(target_crs)
    if _on_datum(source, _WGS84_GEOGRAPHIC) and _on_datum(target, _NAD83_GEOGRAPHIC):
        return _via_null_shift(source, _WGS84_GEOGRAPHIC, _NAD83_GEOGRAPHIC, target)
    if _on_datum(source, _NAD83_GEOGRAPHIC) and _on_datum(target, _WGS84_GEOGRAPHIC):
        return _via_null_shift(source, _NAD83_GEOGRAPHIC, _WGS84_GEOGRAPHIC, target)
    return (Transformer.from_crs(source, target, always_xy=True),)


def _via_null_shift(
    source: CRS, source_geographic: CRS, target_geographic: CRS, target: CRS
) -> tuple[Transformer, ...]:
    # Geographic coordinates are copied as they are from one datum to the other.
    return (
        Transformer.from_crs(source, source_geographic, always_xy=True),
        Transformer.from_crs(target_geographic, target, always_xy=True),
    )


def _on_datum(crs: CRS, geographic: CRS) -> bool:
    geodetic = crs.geodetic_crs
    return geodetic is not None and geodetic.equals(geographic, ignore_axis_order=True)


def _parse_crs(crs: str) -> CRS:
    try:
        return CRS.from_user_input(crs)
    except CRSError as error:
        raise InvalidGeometryError(f"unknown CRS '{crs}'") from error
