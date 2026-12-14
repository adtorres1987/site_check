"""Cruce del terreno con las capas de riesgo y % de área afectada.

Todas las áreas se miden en `AREA_CRS` (EPSG:3310, igual área, metros).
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
    """Parte del terreno que cae en una clase de riesgo.

    Attributes:
        hazard_class: Clase (p. ej. "Very High" o "AE").
        area_m2: Área afectada en metros cuadrados.
        pct: Porcentaje del área del terreno.
        geometry: Parte del terreno que cae en la clase, en `AREA_CRS`.
    """

    hazard_class: str
    area_m2: float
    pct: float
    geometry: BaseGeometry


@dataclass(frozen=True)
class LayerResult:
    """Resultado del terreno contra una capa.

    Attributes:
        layer: Metadatos de la capa (fuente, fecha, estado legal).
        shares: Clases presentes, de mayor a menor porcentaje.
        covered_pct: % del terreno cubierto por alguna zona de la capa.
    """

    layer: LayerInfo
    shares: tuple[ClassShare, ...]
    covered_pct: float

    @property
    def no_data_pct(self) -> float:
        """% del terreno sin datos en esta capa (no significa "sin riesgo")."""
        return max(0.0, FULL_PCT - self.covered_pct)


@dataclass(frozen=True)
class SiteCheckResult:
    """Resultado completo del análisis de un terreno.

    Attributes:
        site_geometry: Terreno validado, en `AREA_CRS`.
        site_area_m2: Área del terreno en metros cuadrados.
        region_name: Región analizada.
        layers: Un resultado por capa de riesgo, en el orden del manifiesto.
        city: Ciudades del terreno (una clase por ciudad; la zona no incorporada se
            llama "Unincorporated <región>"), o `None` si no hay capa de ciudades.
    """

    site_geometry: SiteGeometry
    site_area_m2: float
    region_name: str
    layers: tuple[LayerResult, ...]
    city: LayerResult | None = None


def analyze_site(
    site: SiteInput, source: ReferenceLayerSource, registry: LayerRegistry
) -> SiteCheckResult:
    """Valida el terreno, lo cruza con cada capa de riesgo y nombra sus ciudades.

    Raises:
        InvalidGeometryError: Si el polígono es inválido.
        SiteTooSmallError: Si el terreno es menor que el área mínima (antes de leer capas).
        SiteTooLargeError: Si el terreno supera el área máxima (antes de leer capas).
        OutOfRegionError: Si el terreno queda fuera de la región.
        LayerUnavailableError: Si una capa no se puede leer.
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
    """Comprueba que el área del terreno esté entre el mínimo y el máximo.

    Args:
        site: Terreno en un CRS métrico de igual área.
        min_area_m2: Área mínima en m² (ver `settings.min_site_area_m2`).
        max_area_m2: Área máxima en m² (ver `settings.max_site_area_m2`).

    Raises:
        SiteTooSmallError: Si el área es menor que `min_area_m2`.
        SiteTooLargeError: Si el área es mayor que `max_area_m2`.
    """
    if site.area < min_area_m2:
        raise SiteTooSmallError(site.area, min_area_m2)
    if site.area > max_area_m2:
        raise SiteTooLargeError(site.area, max_area_m2)


def check_in_region(site: BaseGeometry, region: BaseGeometry, region_name: str) -> None:
    """Comprueba que el terreno esté dentro de la región, con tolerancia.

    Raises:
        OutOfRegionError: Si más de `REGION_OUTSIDE_TOLERANCE_PCT` queda fuera.
    """
    outside_pct = FULL_PCT * site.difference(region).area / site.area
    if outside_pct > REGION_OUTSIDE_TOLERANCE_PCT:
        raise OutOfRegionError(region_name)


def calculate_affected_area_pct(
    site: BaseGeometry, zones: Sequence[HazardZone]
) -> tuple[ClassShare, ...]:
    """Calcula el área y el % del terreno que cae en cada clase.

    Las zonas de una misma clase se unen antes de medir, para no contar dos
    veces las que se solapan.

    Args:
        site: Terreno en un CRS métrico de igual área.
        zones: Zonas de una capa, en el mismo CRS.

    Returns:
        Una entrada por clase con área > 0, de mayor a menor porcentaje.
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
    # Cada zona se interseca una sola vez; las piezas sirven para las clases y la cobertura.
    pieces_by_class = _pieces_by_class(site, zones)
    all_pieces = [piece for pieces in pieces_by_class.values() for piece in pieces]
    covered = shapely.union_all(all_pieces).area
    return LayerResult(
        layer=layer,
        shares=_shares_from_pieces(pieces_by_class, site.area),
        covered_pct=FULL_PCT * covered / site.area,
    )
