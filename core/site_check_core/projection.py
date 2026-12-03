"""Reproyección determinista de geometrías.

Política de datum: entre WGS 84 y NAD83 se usa siempre el desplazamiento
nulo (equivale a "NAD83 to WGS 84 (1)", EPSG:1188). Si se deja que PROJ elija,
la transformación depende de la versión de su base de datos: PROJ 9.7 (QGIS 4)
escoge "NAD83 to WGS 84 (54)" y PROJ 9.8 (pip) la (1), con ~12 cm de
diferencia. Fijarla garantiza el mismo resultado en QGIS, el servidor y la web.
Esos centímetros quedan muy por debajo de la precisión de los mapas de riesgo.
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
    """Reproyecta una geometría con la política de datum fija de este módulo.

    Args:
        geometry: Geometría en `source_crs` (x = este/longitud, y = norte/latitud).
        source_crs: CRS de origen (p. ej. "EPSG:4326").
        target_crs: CRS de destino.

    Returns:
        La geometría en `target_crs`.

    Raises:
        InvalidGeometryError: Si alguno de los CRS no existe.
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
    # Las coordenadas geográficas se copian tal cual de un datum al otro.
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
