"""Catálogo de fuentes públicas que descarga `fetch_reference.py`.

Cada fuente apunta a una capa de un servicio ArcGIS REST (MapServer o
FeatureServer). Cambiar una URL o agregar una capa se hace aquí, sin tocar la
lógica de descarga.
"""

from dataclasses import dataclass

from site_check_core.settings import REGION


@dataclass(frozen=True)
class ReferenceSource:
    """Una capa pública que se descarga y recorta a la región.

    Attributes:
        layer_id: Identificador estable; nombra el GPKG y la entrada del manifiesto.
        title: Nombre legible para reportes.
        publisher: Organismo que publica el dato.
        layer_url: URL de la capa REST (termina en el id de la capa).
        info_url: Página oficial con la descripción del dato.
        out_fields: Campos que se conservan.
        class_field: Campo que define la clase de riesgo (vacío si la capa no tiene clases).
        status: Estado legal del dato (p. ej. "adopted", "recommended", "effective").
        notes: Aviso (en inglés) que acompaña al dato en el reporte.
        where: Filtro SQL de ArcGIS, además del rectángulo de la región.
    """

    layer_id: str
    title: str
    publisher: str
    layer_url: str
    info_url: str
    out_fields: tuple[str, ...]
    class_field: str
    status: str
    notes: str
    where: str = "1=1"


REGION_BOUNDARY = ReferenceSource(
    layer_id="region_boundary",
    title="County boundary (TIGERweb Counties)",
    publisher="U.S. Census Bureau",
    layer_url="https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer/1",
    info_url="https://tigerweb.geo.census.gov/tigerwebmain/TIGERweb_main.html",
    out_fields=("GEOID", "NAME"),
    class_field="",
    status="current",
    notes="County boundary used to clip the layers and to check the region.",
)

_CALFIRE_INFO_URL = "https://osfm.fire.ca.gov/fhsz"
_FHSZ_FIELDS = ("SRA", "FHSZ", "FHSZ_Description")

FHSZ_SRA = ReferenceSource(
    layer_id="fhsz_sra",
    title="Fire Hazard Severity Zones in State Responsibility Area (SRA)",
    publisher="CAL FIRE / OSFM",
    layer_url="https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/FHSZSRA_23_3/FeatureServer/0",
    info_url=_CALFIRE_INFO_URL,
    out_fields=_FHSZ_FIELDS,
    class_field="FHSZ_Description",
    status="adopted",
    notes=(
        "Map dated September 29, 2023, adopted January 31, 2024, in effect since April 1, 2024."
    ),
)

FHSZ_LRA = ReferenceSource(
    layer_id="fhsz_lra",
    title="Fire Hazard Severity Zones in Local Responsibility Area (LRA)",
    publisher="CAL FIRE / OSFM",
    layer_url="https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/FHSALRA25_v1_All/FeatureServer/0",
    info_url=_CALFIRE_INFO_URL,
    out_fields=_FHSZ_FIELDS,
    class_field="FHSZ_Description",
    status="recommended",
    notes=(
        "Map recommended by CAL FIRE (dated March 24, 2025). Each city adopts it by "
        "ordinance; check with the local jurisdiction whether it has been adopted."
    ),
)

NFHL_FLOOD_ZONES = ReferenceSource(
    layer_id="nfhl_flood_zones",
    title="National Flood Hazard Layer - Flood Hazard Zones",
    publisher="FEMA",
    layer_url="https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/28",
    info_url="https://hazards.fema.gov/femaportal/wps/portal/NFHLWMS",
    out_fields=("DFIRM_ID", "VERSION_ID", "FLD_ZONE", "ZONE_SUBTY", "SFHA_TF", "STATIC_BFE"),
    class_field="FLD_ZONE",
    status="effective",
    notes=(
        "Effective data only. Preliminary or pending flood data must not be used "
        "for flood insurance."
    ),
)

HAZARD_SOURCES: tuple[ReferenceSource, ...] = (FHSZ_SRA, FHSZ_LRA, NFHL_FLOOD_ZONES)
"""Capas de riesgo que se recortan a la región."""

CITY_LIMITS = ReferenceSource(
    layer_id="city_limits",
    title="City boundaries (CDTFA)",
    publisher="California Department of Tax and Fee Administration (CDTFA)",
    layer_url=(
        "https://services6.arcgis.com/snwvZ3EmaoXJiugR/arcgis/rest/services/"
        "City_and_County_Boundary_Line_Changes/FeatureServer/0"
    ),
    info_url=(
        "https://services6.arcgis.com/snwvZ3EmaoXJiugR/arcgis/rest/services/"
        "City_and_County_Boundary_Line_Changes/FeatureServer"
    ),
    out_fields=("COUNTY", "CITY"),
    class_field="CITY",
    status="current",
    notes=(
        "City boundaries for sales and use tax purposes; they are not precise legal city "
        "limits. Check with the city or the county."
    ),
    where=f"COUNTY='{REGION.county_name}'",
)
"""Ciudades y zona no incorporada (`CITY = "Unincorporated"`) para nombrar la del terreno."""

REFERENCE_SOURCES: tuple[ReferenceSource, ...] = (*HAZARD_SOURCES, CITY_LIMITS)
"""Todo lo que se descarga además del límite de la región."""
