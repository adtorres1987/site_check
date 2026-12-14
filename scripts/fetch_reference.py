"""Download the reference layers, clip them to the region and write the manifest.

Usage:
    python scripts/fetch_reference.py [--out-dir data/reference] [--only <layer_id>]

For each source in `reference_sources.REFERENCE_SOURCES`:
1. Ask the ArcGIS service for the ids that touch the county's bounding box.
2. Download the geometries in chunks of ids (avoids the record limit).
3. Repair the geometries, reproject them to EPSG:3310 and clip them to the county boundary.
4. Save a GeoPackage and record the source, URL, date and CRS in `manifest.json`.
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
    """The remote service returned an error or an unusable result."""


class HttpSession(Protocol):
    """The little of `requests.Session` that is used (allows tests without network)."""

    def post(self, url: str, data: dict[str, Any], *, timeout: float) -> Any:
        """Send a form POST and return the response."""
        ...


@dataclass(frozen=True)
class LayerRecord:
    """Result of downloading a layer, ready for the manifest."""

    source: ReferenceSource
    file_name: str
    feature_count: int
    crs: str
    downloaded_at: datetime


def chunked(items: Sequence[int], size: int) -> list[list[int]]:
    """Split a sequence into fixed-size chunks (the last one may be smaller).

    Raises:
        ValueError: If `size` is not positive.
    """
    if size <= 0:
        raise ValueError(f"Chunk size must be positive, got {size}")
    return [list(items[start : start + size]) for start in range(0, len(items), size)]


def clip_to_boundary(
    layer: gpd.GeoDataFrame, boundary: gpd.GeoDataFrame, target_crs: str
) -> gpd.GeoDataFrame:
    """Repair, reproject and clip a layer to the region boundary.

    Args:
        layer: Input layer in any CRS.
        boundary: Region boundary in any CRS.
        target_crs: Output CRS.

    Returns:
        A layer with only polygonal, valid and non-empty geometries.
    """
    repaired = layer.to_crs(target_crs)
    repaired = repaired.set_geometry(repaired.geometry.make_valid())
    region = boundary.to_crs(target_crs)
    clipped = gpd.clip(repaired, region)
    clipped = clipped.set_geometry(clipped.geometry.apply(keep_polygonal))
    return clipped[clipped.geometry.notna()].reset_index(drop=True)


class ArcGisLayerClient:
    """Download the features of an ArcGIS REST layer, in chunks of ids."""

    def __init__(self, session: HttpSession, chunk_size: int = DEFAULT_CHUNK_SIZE) -> None:
        """Create the client.

        Args:
            session: HTTP session (usually a `requests.Session` with retries).
            chunk_size: How many ids to ask for per request.
        """
        self._session = session
        self._chunk_size = chunk_size

    def fetch(self, source: ReferenceSource, bounds: Bounds) -> gpd.GeoDataFrame:
        """Download the features of `source` that touch `bounds` (EPSG:4326).

        Raises:
            FetchError: If the service fails, returns no features, or returns
                fewer features than the ids asked for (incomplete download).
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
        """Run `/query` on the layer and return the JSON response.

        Raises:
            FetchError: If the service answers with an `error` object.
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
    """Build the content of `manifest.json` from the downloaded layers."""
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
    """Add or replace the newly downloaded layers in a manifest; the rest is unchanged."""
    layers = dict(existing["layers"])
    layers.update(build_manifest(existing["region"], records)["layers"])
    return {**existing, "layers": layers}


def build_session() -> requests.Session:
    """Create an HTTP session with retries and exponential backoff."""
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
    """Download the county boundary set in `settings.REGION`.

    Raises:
        FetchError: If the service does not return exactly one county.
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
    """Save a layer as a GeoPackage and return its manifest record."""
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
    """Download the region boundary and each layer, and save them."""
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
    """Download each layer inside the region's bounding box, clip it and save it."""
    min_x, min_y, max_x, max_y = (float(value) for value in boundary.total_bounds)
    bounds: Bounds = (min_x, min_y, max_x, max_y)
    records = []
    for source in sources:
        raw = client.fetch(source, bounds)
        clipped = clip_to_boundary(raw, boundary, target_crs=AREA_CRS)
        records.append(save_layer(clipped, source, out_dir))
    return records


def write_manifest(out_dir: Path, manifest: dict[str, Any]) -> Path:
    """Write `manifest.json` in `out_dir` and return its path."""
    path = out_dir / MANIFEST_FILE_NAME
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def update_layers(out_dir: Path, sources: Sequence[ReferenceSource]) -> dict[str, Any]:
    """Download only `sources` and add them to the manifest that already exists in `out_dir`.

    The region boundary is downloaded for clipping, but it is not saved again.
    """
    existing = json.loads((out_dir / MANIFEST_FILE_NAME).read_text(encoding="utf-8"))
    client = ArcGisLayerClient(session=build_session())
    boundary = fetch_region_boundary(client)
    return merge_manifest(existing, fetch_clipped(client, boundary, sources, out_dir))


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Read the arguments: `--out-dir` and, optionally, `--only <layer_id>` (repeatable)."""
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
    """Command-line entry point."""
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
