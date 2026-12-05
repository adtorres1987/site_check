"""Algoritmo de Processing "Site check": adapta QGIS a `site_check_core`.

Aquí solo se traduce entre objetos de QGIS y del núcleo. El cálculo, la
validación y los errores viven en `site_check_core`.
"""

import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import shapely
from qgis.core import (
    NULL,
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsFeatureSink,
    QgsField,
    QgsFields,
    QgsGeometry,
    QgsProcessingAlgorithm,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingFeedback,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
    QgsProcessingParameterFile,
    QgsProcessingParameterFileDestination,
    QgsSettings,
)
from qgis.PyQt.QtCore import QMetaType
from shapely import wkb
from shapely.geometry.base import BaseGeometry

from site_check_core.errors import SiteCheckError
from site_check_core.geometry import SiteInput
from site_check_core.layers import LayerRegistry, load_manifest
from site_check_core.overlay import SiteCheckResult, analyze_site
from site_check_core.report import SiteReport, build_reports
from site_check_core.settings import AREA_CRS, REFERENCE_DATA_DIR_ENV
from site_check_core.sources import GeoPackageLayerSource
from site_check_core.tabulate import result_rows

INPUT = "INPUT"
REFERENCE_DIR = "REFERENCE_DIR"
OUTPUT_TABLE = "OUTPUT_TABLE"
OUTPUT_ZONES = "OUTPUT_ZONES"
NAME_FIELD = "NAME_FIELD"
OUTPUT_REPORT = "OUTPUT_REPORT"
DEFAULT_SITE_NAME = "Parcel {fid}"
MANIFEST_FILE_NAME = "manifest.json"
FULL_PROGRESS = 100.0
REFERENCE_DIR_SETTING = "SiteCheck/referenceDir"
"""Ajuste de QGIS donde se recuerda la última carpeta de datos de referencia usada."""

_TEXT = QMetaType.Type.QString
_REAL = QMetaType.Type.Double
_INTEGER = QMetaType.Type.LongLong
TABLE_FIELDS = (
    ("input_fid", _INTEGER),
    ("layer_id", _TEXT),
    ("layer_title", _TEXT),
    ("hazard_class", _TEXT),
    ("area_m2", _REAL),
    ("pct", _REAL),
    ("status", _TEXT),
    ("publisher", _TEXT),
    ("source_url", _TEXT),
    ("downloaded_at", _TEXT),
)
ZONE_FIELDS = (
    ("input_fid", _INTEGER),
    ("layer_id", _TEXT),
    ("hazard_class", _TEXT),
    ("area_m2", _REAL),
    ("pct", _REAL),
)


class SiteCheckAlgorithm(QgsProcessingAlgorithm):
    """Cruza cada polígono de entrada con las capas de riesgo de referencia."""

    def name(self) -> str:
        """Identificador: `sitecheck:analyzesite`."""
        return "analyzesite"

    def displayName(self) -> str:  # noqa: N802 (nombre exigido por QGIS)
        """Nombre visible en la caja de herramientas."""
        return "Site check (hazard overlay)"

    def shortHelpString(self) -> str:  # noqa: N802 (nombre exigido por QGIS)
        """Ayuda que se muestra junto al formulario del algoritmo."""
        return (
            "Overlays each input polygon on the fire (CAL FIRE FHSZ) and flood (FEMA NFHL) "
            "reference layers and reports the area and % affected by each class, with the "
            "source and date of every dataset. Areas are measured in EPSG:3310. "
            "'No data' means the layer does not cover that part of the parcel; it does not "
            "mean there is no risk. Self-intersecting polygons are rejected. Optionally writes "
            "one PDF with a section per parcel, named after the chosen field."
        )

    def createInstance(self) -> "SiteCheckAlgorithm":  # noqa: N802 (nombre exigido por QGIS)
        """Devuelve una instancia nueva para cada ejecución."""
        return SiteCheckAlgorithm()

    def initAlgorithm(self, config: dict[str, Any] | None = None) -> None:  # noqa: N802
        """Declara las entradas y salidas."""
        self.addParameter(
            QgsProcessingParameterFeatureSource(
                INPUT, "Parcel polygons", [Qgis.ProcessingSourceType.VectorPolygon]
            )
        )
        self.addParameter(
            QgsProcessingParameterFile(
                REFERENCE_DIR,
                "Reference data folder (contains manifest.json)",
                behavior=Qgis.ProcessingFileParameterBehavior.Folder,
                defaultValue=_default_reference_dir(),
            )
        )
        self.addParameter(
            QgsProcessingParameterField(
                NAME_FIELD,
                "Parcel name field (used in the PDF)",
                parentLayerParameterName=INPUT,
                optional=True,
            )
        )
        self.addParameter(QgsProcessingParameterFeatureSink(OUTPUT_TABLE, "Site check table"))
        self.addParameter(QgsProcessingParameterFeatureSink(OUTPUT_ZONES, "Site check zones"))
        self.addParameter(
            QgsProcessingParameterFileDestination(
                OUTPUT_REPORT,
                "PDF report (one section per parcel)",
                fileFilter="PDF files (*.pdf)",
                optional=True,
                createByDefault=False,
            )
        )

    def processAlgorithm(  # noqa: N802 (nombre exigido por QGIS)
        self,
        parameters: dict[str, Any],
        context: QgsProcessingContext,
        feedback: QgsProcessingFeedback,
    ) -> dict[str, Any]:
        """Analiza cada entidad y escribe la tabla y las zonas resultantes."""
        source = self.parameterAsSource(parameters, INPUT, context)
        if source is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, INPUT))
        registry = _load_registry(self.parameterAsFile(parameters, REFERENCE_DIR, context))
        table, table_id = self._sink(parameters, context, OUTPUT_TABLE, TABLE_FIELDS, None)
        zones, zones_id = self._sink(parameters, context, OUTPUT_ZONES, ZONE_FIELDS, AREA_CRS)
        name_field = self.parameterAsString(parameters, NAME_FIELD, context)
        report_path = self.parameterAsFileOutput(parameters, OUTPUT_REPORT, context)
        reports: list[SiteReport] = []
        crs = _crs_identifier(source.sourceCrs())
        layers = GeoPackageLayerSource(registry)
        total = source.featureCount() or 1
        for index, feature in enumerate(source.getFeatures()):
            if feedback.isCanceled():
                break
            result = _analyze_feature(feature, crs, layers, registry)
            _write_table(table, feature.id(), result)
            _write_zones(zones, feature.id(), result)
            if report_path:
                reports.append(SiteReport(_site_name(feature, name_field), result))
            feedback.setProgress(FULL_PROGRESS * (index + 1) / total)
        if reports:
            _write_report(Path(report_path), reports)
        return {OUTPUT_TABLE: table_id, OUTPUT_ZONES: zones_id, OUTPUT_REPORT: report_path}

    def _sink(
        self,
        parameters: dict[str, Any],
        context: QgsProcessingContext,
        name: str,
        fields: tuple[tuple[str, Any], ...],
        crs: str | None,
    ) -> tuple[QgsFeatureSink, str]:
        geometry_type = Qgis.WkbType.MultiPolygon if crs else Qgis.WkbType.NoGeometry
        sink_crs = QgsCoordinateReferenceSystem(crs) if crs else QgsCoordinateReferenceSystem()
        sink, sink_id = self.parameterAsSink(
            parameters, name, context, _qgs_fields(fields), geometry_type, sink_crs
        )
        if sink is None:
            raise QgsProcessingException(self.invalidSinkError(parameters, name))
        return sink, sink_id


def _default_reference_dir() -> str:
    remembered = str(QgsSettings().value(REFERENCE_DIR_SETTING, "") or "")
    return os.environ.get(REFERENCE_DATA_DIR_ENV) or remembered


def _load_registry(folder: str) -> LayerRegistry:
    if not folder:
        raise QgsProcessingException(
            f"Choose the reference data folder or set {REFERENCE_DATA_DIR_ENV}."
        )
    try:
        registry = load_manifest(Path(folder) / MANIFEST_FILE_NAME)
    except SiteCheckError as error:
        raise QgsProcessingException(str(error)) from error
    QgsSettings().setValue(REFERENCE_DIR_SETTING, folder)
    return registry


def _analyze_feature(
    feature: QgsFeature, crs: str, layers: GeoPackageLayerSource, registry: LayerRegistry
) -> SiteCheckResult:
    try:
        return analyze_site(SiteInput(_to_shapely(feature.geometry()), crs), layers, registry)
    except SiteCheckError as error:
        raise QgsProcessingException(f"Feature {feature.id()}: {error}") from error


def _to_shapely(geometry: QgsGeometry) -> BaseGeometry:
    # `segmentize` también convierte los tipos curvos sin arcos (MultiSurface de
    # ArcGIS) en lineales; shapely no lee ningún tipo curvo.
    linear = geometry.constGet().segmentize()
    linear.dropZValue()
    linear.dropMValue()
    return wkb.loads(bytes(linear.asWkb()))


def _crs_identifier(crs: QgsCoordinateReferenceSystem) -> str:
    return str(crs.authid() or crs.toWkt(Qgis.CrsWktVariant.Preferred))


def _qgs_fields(fields: tuple[tuple[str, Any], ...]) -> QgsFields:
    qgs_fields = QgsFields()
    for name, field_type in fields:
        qgs_fields.append(QgsField(name, field_type))
    return qgs_fields


def _write_table(sink: QgsFeatureSink, input_fid: int, result: SiteCheckResult) -> None:
    for row in result_rows(result):
        feature = QgsFeature()
        feature.setAttributes(
            [
                input_fid,
                row.layer_id,
                row.layer_title,
                row.hazard_class,
                row.area_m2,
                row.pct,
                row.status,
                row.publisher,
                row.source_url,
                row.downloaded_at,
            ]
        )
        sink.addFeature(feature, QgsFeatureSink.Flag.FastInsert)


def _write_zones(sink: QgsFeatureSink, input_fid: int, result: SiteCheckResult) -> None:
    for layer in result.layers:
        for share in layer.shares:
            geometry = QgsGeometry()
            geometry.fromWkb(shapely.to_wkb(share.geometry))
            geometry.convertToMultiType()
            feature = QgsFeature()
            feature.setGeometry(geometry)
            feature.setAttributes(
                [input_fid, layer.layer.layer_id, share.hazard_class, share.area_m2, share.pct]
            )
            sink.addFeature(feature, QgsFeatureSink.Flag.FastInsert)


def _site_name(feature: QgsFeature, name_field: str) -> str:
    value = feature[name_field] if name_field else None
    if value is None or value == NULL or str(value).strip() == "":
        return DEFAULT_SITE_NAME.format(fid=feature.id())
    return str(value)


def _write_report(path: Path, reports: list[SiteReport]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(build_reports(reports, datetime.now(UTC)))
