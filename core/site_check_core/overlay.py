"""Overlay of the site on the hazard layers and % of affected area.

All areas are measured in `AREA_CRS` (EPSG:3310, equal area, meters).
"""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

import shapely
from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry

from site_check_core.errors import OutOfRegionError, SiteTooLargeError, SiteTooSmallError
from site_check_core.geometry import (
    SiteGeometry,
    SiteInput,
    keep_polygonal,
    prepare_site_geometry,
)
from site_check_core.layers import UNINCORPORATED_CITY, LayerInfo, LayerRegistry
from site_check_core.settings import (
    REGION_OUTSIDE_TOLERANCE_PCT,
    max_site_area_m2,
    min_site_area_m2,
)
from site_check_core.sources import HazardZone, ReferenceLayerSource

FULL_PCT = 100.0


@dataclass(frozen=True)
class ClassShare:
    """Part of the site that falls in a hazard class.

    Attributes:
        hazard_class: Class (e.g. "Very High" or "AE").
        area_m2: Affected area in square meters.
        pct: Percentage of the site area.
        geometry: Part of the site that falls in the class, in `AREA_CRS`.
    """

    hazard_class: str
    area_m2: float
    pct: float
    geometry: BaseGeometry


@dataclass(frozen=True)
class LayerResult:
    """Result of the site against one layer.

    Attributes:
        layer: Layer metadata (source, date, legal status).
        shares: Classes present, from the largest to the smallest percentage.
        covered_pct: % of the site covered by some zone of the layer.
    """

    layer: LayerInfo
    shares: tuple[ClassShare, ...]
    covered_pct: float

    @property
    def no_data_pct(self) -> float:
        """% of the site without data in this layer (it does not mean "no risk")."""
        return max(0.0, FULL_PCT - self.covered_pct)


@dataclass(frozen=True)
class SiteCheckResult:
    """Full result of a site analysis.

    Attributes:
        site_geometry: Validated site, in `AREA_CRS`.
        site_area_m2: Site area in square meters.
        region_name: Analyzed region.
        layers: One result per hazard layer, in manifest order.
        city: Cities of the site (one class per city; the unincorporated area is
            called "Unincorporated <region>"), or `None` without a city layer.
    """

    site_geometry: SiteGeometry
    site_area_m2: float
    region_name: str
    layers: tuple[LayerResult, ...]
    city: LayerResult | None = None


def analyze_site(
    site: SiteInput, source: ReferenceLayerSource, registry: LayerRegistry
) -> SiteCheckResult:
    """Validate the site, overlay it on each hazard layer and name its cities.

    Raises:
        InvalidGeometryError: If the polygon is invalid.
        SiteTooSmallError: If the site is under the minimum area (before reading layers).
        SiteTooLargeError: If the site is over the maximum area (before reading layers).
        OutOfRegionError: If the site is outside the region.
        LayerUnavailableError: If a layer cannot be read.
    """
    geometry = prepare_site_geometry(site.geometry, site.crs)
    check_site_area(geometry, min_area_m2=min_site_area_m2(), max_area_m2=max_site_area_m2())
    check_in_region(geometry, source.region_boundary(), registry.region_name)
    layers = tuple(
        _analyze_layer(geometry, layer, source.zones_intersecting(layer, geometry))
        for layer in registry.hazard_layers()
    )
    return SiteCheckResult(
        site_geometry=geometry,
        site_area_m2=geometry.area,
        region_name=registry.region_name,
        layers=layers,
        city=_analyze_city(geometry, source, registry),
    )


def _analyze_city(
    site: BaseGeometry, source: ReferenceLayerSource, registry: LayerRegistry
) -> LayerResult | None:
    layer = registry.city_layer()
    if layer is None:
        return None
    unincorporated = f"{UNINCORPORATED_CITY} {registry.region_name}"
    zones = [
        HazardZone(unincorporated, zone.geometry)
        if zone.hazard_class == UNINCORPORATED_CITY
        else zone
        for zone in source.zones_intersecting(layer, site)
    ]
    return _analyze_layer(site, layer, zones)


def check_site_area(site: BaseGeometry, *, min_area_m2: float, max_area_m2: float) -> None:
    """Check that the site area is between the minimum and the maximum.

    Args:
        site: Site in an equal-area metric CRS.
        min_area_m2: Minimum area in m² (see `settings.min_site_area_m2`).
        max_area_m2: Maximum area in m² (see `settings.max_site_area_m2`).

    Raises:
        SiteTooSmallError: If the area is under `min_area_m2`.
        SiteTooLargeError: If the area is over `max_area_m2`.
    """
    if site.area < min_area_m2:
        raise SiteTooSmallError(site.area, min_area_m2)
    if site.area > max_area_m2:
        raise SiteTooLargeError(site.area, max_area_m2)


def check_in_region(site: BaseGeometry, region: BaseGeometry, region_name: str) -> None:
    """Check that the site is inside the region, with a tolerance.

    Raises:
        OutOfRegionError: If more than `REGION_OUTSIDE_TOLERANCE_PCT` is outside.
    """
    outside_pct = FULL_PCT * site.difference(region).area / site.area
    if outside_pct > REGION_OUTSIDE_TOLERANCE_PCT:
        raise OutOfRegionError(region_name)


def calculate_affected_area_pct(
    site: BaseGeometry, zones: Sequence[HazardZone]
) -> tuple[ClassShare, ...]:
    """Compute the area and % of the site that falls in each class.

    Zones of the same class are merged before measuring, so overlapping zones
    are not counted twice.

    Args:
        site: Site in an equal-area metric CRS.
        zones: Zones of a layer, in the same CRS.

    Returns:
        One entry per class with area > 0, from the largest to the smallest percentage.
    """
    return _shares_from_pieces(_pieces_by_class(site, zones), site.area)


def _pieces_by_class(
    site: BaseGeometry, zones: Sequence[HazardZone]
) -> dict[str, list[BaseGeometry]]:
    pieces: dict[str, list[BaseGeometry]] = defaultdict(list)
    for zone in zones:
        pieces[zone.hazard_class].append(zone.geometry.intersection(site))
    return pieces


def _shares_from_pieces(
    pieces_by_class: dict[str, list[BaseGeometry]], site_area: float
) -> tuple[ClassShare, ...]:
    shares = [
        _class_share(hazard_class, pieces, site_area)
        for hazard_class, pieces in pieces_by_class.items()
    ]
    return tuple(sorted((share for share in shares if share.area_m2 > 0), key=lambda s: -s.pct))


def _class_share(hazard_class: str, pieces: list[BaseGeometry], site_area: float) -> ClassShare:
    piece = keep_polygonal(shapely.union_all(pieces)) or Polygon()
    return ClassShare(
        hazard_class=hazard_class,
        area_m2=piece.area,
        pct=FULL_PCT * piece.area / site_area,
        geometry=piece,
    )


def _analyze_layer(
    site: BaseGeometry, layer: LayerInfo, zones: Sequence[HazardZone]
) -> LayerResult:
    # Each zone is intersected once; the pieces serve both the classes and the coverage.
    pieces_by_class = _pieces_by_class(site, zones)
    all_pieces = [piece for pieces in pieces_by_class.values() for piece in pieces]
    covered = shapely.union_all(all_pieces).area
    return LayerResult(
        layer=layer,
        shares=_shares_from_pieces(pieces_by_class, site.area),
        covered_pct=FULL_PCT * covered / site.area,
    )
