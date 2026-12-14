"""Turn core results and errors into JSON.

It is the shared format of the server (QGIS Server) and the web API: both use
these functions, so they cannot give different numbers for the same site.
Geometries come out as GeoJSON, in `WEB_CRS` (EPSG:4326), ready for MapLibre.
"""

import json
from typing import Any

import shapely
from shapely.geometry.base import BaseGeometry

from site_check_core.errors import SiteCheckError
from site_check_core.overlay import LayerResult, SiteCheckResult
from site_check_core.projection import reproject
from site_check_core.settings import AREA_CRS, WEB_CRS
from site_check_core.tabulate import NO_DATA_CLASS, result_rows

RESULT_SCHEMA_VERSION = 1
"""Version of the JSON format; bump it on an incompatible change."""


def result_to_dict(result: SiteCheckResult) -> dict[str, Any]:
    """Turn the result of an analysis into a JSON-ready dictionary.

    Percentages and areas are the core's, not rounded. Each layer carries
    its classes (including "No data", without geometry) with the source and date.

    Args:
        result: Result of `analyze_site`.

    Returns:
        A dictionary with `schema_version`, `region`, `site_area_m2`, `site`
        (GeoJSON), `layers` and `jurisdictions` (every city of the site with its
        area and %, unfiltered; empty without a city layer).
    """
    return {
        "schema_version": RESULT_SCHEMA_VERSION,
        "region": result.region_name,
        "site_area_m2": result.site_area_m2,
        "site": _to_web_geojson(result.site_geometry),
        "layers": [_layer_to_dict(layer, result) for layer in result.layers],
        "jurisdictions": _jurisdictions(result.city),
    }


def _jurisdictions(city: LayerResult | None) -> list[dict[str, Any]]:
    if city is None:
        return []
    return [
        {"name": share.hazard_class, "area_m2": share.area_m2, "pct": share.pct}
        for share in city.shares
    ]


def error_to_dict(error: SiteCheckError) -> dict[str, str]:
    """Turn a core error into a JSON-ready dictionary.

    Args:
        error: Domain error (`InvalidGeometryError`, `OutOfRegionError`...).

    Returns:
        `{"error": <tipo>, "message": <mensaje legible>}`.
    """
    return {"error": type(error).__name__, "message": str(error)}


def _layer_to_dict(layer: LayerResult, result: SiteCheckResult) -> dict[str, Any]:
    info = layer.layer
    geometries = {share.hazard_class: share.geometry for share in layer.shares}
    rows = [row for row in result_rows(result) if row.layer_id == info.layer_id]
    return {
        "layer_id": info.layer_id,
        "title": info.title,
        "publisher": info.publisher,
        "status": info.status,
        "notes": info.notes,
        "source_url": info.source_url,
        "info_url": info.info_url,
        "downloaded_at": info.downloaded_at.isoformat(),
        "classes": [
            {
                "hazard_class": row.hazard_class,
                "area_m2": row.area_m2,
                "pct": row.pct,
                "geometry": _class_geometry(row.hazard_class, geometries),
            }
            for row in rows
        ],
    }


def _class_geometry(
    hazard_class: str, geometries: dict[str, BaseGeometry]
) -> dict[str, Any] | None:
    if hazard_class == NO_DATA_CLASS:
        return None
    return _to_web_geojson(geometries[hazard_class])


def _to_web_geojson(geometry: BaseGeometry) -> dict[str, Any]:
    geojson: dict[str, Any] = json.loads(shapely.to_geojson(reproject(geometry, AREA_CRS, WEB_CRS)))
    return geojson
