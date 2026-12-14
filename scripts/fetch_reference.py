"""Descarga las capas de referencia, las recorta a la región y escribe el manifiesto.

Uso:
    python scripts/fetch_reference.py [--out-dir data/reference]

Por cada fuente de `reference_sources.HAZARD_SOURCES`:
1. Pide al servicio ArcGIS los ids que tocan el rectángulo del condado.
2. Descarga las geometrías por bloques de ids (evita el límite de registros).
3. Repara geometrías, reproyecta a EPSG:3310 y recorta al límite del condado.
4. Guarda un GeoPackage y registra fuente, URL, fecha y CRS en `manifest.json`.
"""

import argparse
import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import geopandas as gpd
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from reference_sources import REFERENCE_SOURCES, REGION_BOUNDARY, ReferenceSource
from site_check_core.geometry import keep_polygonal
from site_check_core.settings import AREA_CRS, REGION, WEB_CRS, reference_data_dir

logger = logging.getLogger("fetch_reference")

DEFAULT_CHUNK_SIZE = 100
REQUEST_TIMEOUT_S = 180.0
MAX_RETRIES = 5
RETRY_BACKOFF_S = 2.0
RETRY_STATUS_CODES = (429, 500, 502, 503, 504)
MANIFEST_FILE_NAME = "manifest.json"
MANIFEST_VERSION = 1

Bounds = tuple[float, float, float, float]


class FetchError(RuntimeError):
    """El servicio remoto devolvió un error o un resultado inutilizable."""


class HttpSession(Protocol):
    """Lo mínimo que se usa de `requests.Session` (permite tests sin red)."""

    def post(self, url: str, data: dict[str, Any], *, timeout: float) -> Any:
        """Envía un POST de formulario y devuelve la respuesta."""
        ...


@dataclass(frozen=True)
class LayerRecord:
    """Resultado de descargar una capa, listo para el manifiesto."""

    source: ReferenceSource
    file_name: str
    feature_count: int
    crs: str
    downloaded_at: datetime


def chunked(items: Sequence[int], size: int) -> list[list[int]]:
    """Parte una secuencia en bloques de tamaño fijo (el último puede ser menor).

    Raises:
        ValueError: Si `size` no es positivo.
    """
    if size <= 0:
        raise ValueError(f"Chunk size must be positive, got {size}")
    return [list(items[start : start + size]) for start in range(0, len(items), size)]


def clip_to_boundary(
    layer: gpd.GeoDataFrame, boundary: gpd.GeoDataFrame, target_crs: str
) -> gpd.GeoDataFrame:
    """Repara, reproyecta y recorta una capa al límite de la región.

    Args:
        layer: Capa de entrada en cualquier CRS.
        boundary: Límite de la región en cualquier CRS.
        target_crs: CRS de salida.

    Returns:
        Capa con solo geometrías poligonales, válidas y no vacías.
    """
    repaired = layer.to_crs(target_crs)
    repaired = repaired.set_geometry(repaired.geometry.make_valid())
    region = boundary.to_crs(target_crs)
    clipped = gpd.clip(repaired, region)
    clipped = clipped.set_geometry(clipped.geometry.apply(keep_polygonal))
    return clipped[clipped.geometry.notna()].reset_index(drop=True)


class ArcGisLayerClient:
    """Descarga entidades de una capa ArcGIS REST, por bloques de ids."""

    def __init__(self, session: HttpSession, chunk_size: int = DEFAULT_CHUNK_SIZE) -> None:
        """Crea el cliente.

        Args:
            session: Sesión HTTP (normalmente `requests.Session` con reintentos).
            chunk_size: Cuántos ids pedir por petición.
        """
        self._session = session
        self._chunk_size = chunk_size

    def fetch(self, source: ReferenceSource, bounds: Bounds) -> gpd.GeoDataFrame:
        """Descarga las entidades de `source` que tocan `bounds` (EPSG:4326).

        Raises:
            FetchError: Si el servicio falla, no devuelve entidades o devuelve
                menos entidades que los ids pedidos (descarga incompleta).
        """
        object_ids = self._fetch_object_ids(source, bounds)
        frames = [self._fetch_chunk(source, ids) for ids in chunked(object_ids, self._chunk_size)]
        layer = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=WEB_CRS)
        if len(layer) != len(object_ids):
            raise FetchError(
                f"{source.layer_id}: expected {len(object_ids)} features, got {len(layer)}"
            )
        logger.info("%s: %d features downloaded", source.layer_id, len(layer))
        return layer

    def _fetch_object_ids(self, source: ReferenceSource, bounds: Bounds) -> list[int]:
        payload = self.query(
            source,
            {
                "where": source.where,
                "geometry": ",".join(str(value) for value in bounds),
                "geometryType": "esriGeometryEnvelope",
                "inSR": "4326",
                "spatialRel": "esriSpatialRelIntersects",
                "returnIdsOnly": "true",
                "f": "json",
            },
        )
        object_ids = payload.get("objectIds") or []
        if not object_ids:
            raise FetchError(f"{source.layer_id}: no features intersect {bounds}")
        return sorted(object_ids)

    def _fetch_chunk(self, source: ReferenceSource, object_ids: list[int]) -> gpd.GeoDataFrame:
        payload = self.query(
            source,
            {
                "objectIds": ",".join(str(object_id) for object_id in object_ids),
                "outFields": ",".join(source.out_fields),
                "outSR": "4326",
                "returnGeometry": "true",
                "f": "geojson",
            },
        )
        return gpd.GeoDataFrame.from_features(payload["features"], crs=WEB_CRS)

    def query(self, source: ReferenceSource, params: dict[str, str]) -> dict[str, Any]:
        """Ejecuta `/query` sobre la capa y devuelve el JSON de respuesta.

        Raises:
            FetchError: Si el servicio responde con un objeto `error`.
        """
        response = self._session.post(
            f"{source.layer_url}/query", data=params, timeout=REQUEST_TIMEOUT_S
        )
        response.raise_for_status()
        payload: dict[str, Any] = response.json()
        if "error" in payload:
            message = payload["error"].get("message", "unknown error")
            raise FetchError(f"{source.layer_id}: service error: {message}")
        return payload


def build_manifest(region_name: str, records: Sequence[LayerRecord]) -> dict[str, Any]:
    """Arma el contenido de `manifest.json` a partir de las capas descargadas."""
    return {
        "manifest_version": MANIFEST_VERSION,
        "region": region_name,
        "layers": {record.source.layer_id: _manifest_entry(record) for record in records},
    }


def _manifest_entry(record: LayerRecord) -> dict[str, Any]:
    source = record.source
    return {
        "title": source.title,
        "publisher": source.publisher,
        "source_url": source.layer_url,
        "info_url": source.info_url,
        "status": source.status,
        "class_field": source.class_field,
        "notes": source.notes,
        "file": record.file_name,
        "layer_name": source.layer_id,
        "crs": record.crs,
        "feature_count": record.feature_count,
        "downloaded_at": record.downloaded_at.isoformat(),
    }


def merge_manifest(existing: dict[str, Any], records: Sequence[LayerRecord]) -> dict[str, Any]:
    """Añade o reemplaza en un manifiesto las capas recién descargadas; el resto no cambia."""
    layers = dict(existing["layers"])
    layers.update(build_manifest(existing["region"], records)["layers"])
    return {**existing, "layers": layers}


def build_session() -> requests.Session:
    """Crea una sesión HTTP con reintentos y espera exponencial."""
    retry = Retry(
        total=MAX_RETRIES,
        backoff_factor=RETRY_BACKOFF_S,
        status_forcelist=RETRY_STATUS_CODES,
        allowed_methods=frozenset({"GET", "POST"}),
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def fetch_region_boundary(client: ArcGisLayerClient) -> gpd.GeoDataFrame:
    """Descarga el límite del condado configurado en `settings.REGION`.

    Raises:
        FetchError: Si el servicio no devuelve exactamente un condado.
    """
    query = {
        "where": f"GEOID='{REGION.county_geoid}'",
        "outFields": ",".join(REGION_BOUNDARY.out_fields),
        "outSR": "4326",
        "f": "geojson",
    }
    payload = client.query(REGION_BOUNDARY, query)
    features = payload.get("features", [])
    if len(features) != 1:
        raise FetchError(f"Expected one county for {REGION.county_geoid}, got {len(features)}")
    return gpd.GeoDataFrame.from_features(features, crs=WEB_CRS)


def save_layer(layer: gpd.GeoDataFrame, source: ReferenceSource, out_dir: Path) -> LayerRecord:
    """Guarda una capa como GeoPackage y devuelve su registro para el manifiesto."""
    file_name = f"{source.layer_id}.gpkg"
    layer.to_file(out_dir / file_name, layer=source.layer_id, driver="GPKG")
    logger.info("%s: %d features saved to %s", source.layer_id, len(layer), file_name)
    return LayerRecord(
        source=source,
        file_name=file_name,
        feature_count=len(layer),
        crs=AREA_CRS,
        downloaded_at=datetime.now(UTC),
    )


def fetch_all(out_dir: Path, sources: Sequence[ReferenceSource]) -> list[LayerRecord]:
    """Descarga el límite de la región y cada capa, y las guarda."""
    out_dir.mkdir(parents=True, exist_ok=True)
    client = ArcGisLayerClient(session=build_session())
    boundary = fetch_region_boundary(client)
    records = [save_layer(boundary.to_crs(AREA_CRS), REGION_BOUNDARY, out_dir)]
    return records + fetch_clipped(client, boundary, sources, out_dir)


def fetch_clipped(
    client: ArcGisLayerClient,
    boundary: gpd.GeoDataFrame,
    sources: Sequence[ReferenceSource],
    out_dir: Path,
) -> list[LayerRecord]:
    """Descarga cada capa dentro del rectángulo de la región, la recorta y la guarda."""
    min_x, min_y, max_x, max_y = (float(value) for value in boundary.total_bounds)
    bounds: Bounds = (min_x, min_y, max_x, max_y)
    records = []
    for source in sources:
        raw = client.fetch(source, bounds)
        clipped = clip_to_boundary(raw, boundary, target_crs=AREA_CRS)
        records.append(save_layer(clipped, source, out_dir))
    return records


def write_manifest(out_dir: Path, manifest: dict[str, Any]) -> Path:
    """Escribe `manifest.json` en `out_dir` y devuelve su ruta."""
    path = out_dir / MANIFEST_FILE_NAME
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def update_layers(out_dir: Path, sources: Sequence[ReferenceSource]) -> dict[str, Any]:
    """Descarga solo `sources` y las añade al manifiesto que ya existe en `out_dir`.

    El límite de la región se descarga para recortar, pero no se vuelve a guardar.
    """
    existing = json.loads((out_dir / MANIFEST_FILE_NAME).read_text(encoding="utf-8"))
    client = ArcGisLayerClient(session=build_session())
    boundary = fetch_region_boundary(client)
    return merge_manifest(existing, fetch_clipped(client, boundary, sources, out_dir))


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Lee los argumentos: `--out-dir` y, opcionalmente, `--only <layer_id>` (repetible)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--out-dir", type=Path, default=reference_data_dir())
    parser.add_argument(
        "--only",
        action="append",
        choices=[source.layer_id for source in REFERENCE_SOURCES],
        help="download only this layer and update its entry in an existing manifest.json",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    """Punto de entrada de la línea de comandos."""
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.only:
        sources = [source for source in REFERENCE_SOURCES if source.layer_id in args.only]
        manifest = update_layers(args.out_dir, sources)
    else:
        manifest = build_manifest(REGION.name, fetch_all(args.out_dir, REFERENCE_SOURCES))
    manifest_path = write_manifest(args.out_dir, manifest)
    logger.info("Manifest written to %s", manifest_path)


if __name__ == "__main__":
    main()
