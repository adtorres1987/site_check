# Datos

## `reference/` (no se sube a git)

Lo genera `python scripts/fetch_reference.py`. Cada capa se recorta al límite del condado de San Bernardino, se reproyecta a **EPSG:3310** (California Albers, metros) y se guarda como un GeoPackage con una sola capa del mismo nombre.

| Archivo | Fuente | Estado legal |
|---|---|---|
| `region_boundary.gpkg` | Census TIGERweb, Counties (GEOID 06071) | límite vigente |
| `fhsz_sra.gpkg` | CAL FIRE / OSFM, FHSZ en SRA (mapa del 29-sep-2023, vigente desde el 1-abr-2024) | adoptado |
| `fhsz_lra.gpkg` | CAL FIRE / OSFM, FHSZ en LRA (mapa del 24-mar-2025) | **recomendado**: cada ciudad lo adopta por ordenanza |
| `nfhl_flood_zones.gpkg` | FEMA NFHL, Flood Hazard Zones (capa 28) | effective |

Las URL exactas de los servicios están en `scripts/reference_sources.py`.

### `manifest.json`

```json
{
  "manifest_version": 1,
  "region": "San Bernardino County, CA",
  "layers": {
    "fhsz_sra": {
      "title": "...", "publisher": "CAL FIRE / OSFM",
      "source_url": "<URL de la capa REST>", "info_url": "<página oficial>",
      "status": "adopted", "notes": "<aviso para el reporte>",
      "file": "fhsz_sra.gpkg", "layer_name": "fhsz_sra",
      "crs": "EPSG:3310", "feature_count": 0,
      "downloaded_at": "<ISO 8601, UTC>"
    }
  }
}
```

### Campos útiles

- **FHSZ:** `FHSZ` (1 = Moderate, 2 = High, 3 = Very High; en LRA también -3 = NonWildland) y `FHSZ_Description`. Las zonas federales (FRA) no tienen FHSZ: un hueco en la capa no significa "sin riesgo".
- **NFHL:** `FLD_ZONE` (A, AE, X…), `ZONE_SUBTY` y `SFHA_TF` (`T` = dentro de la zona especial de inundación).

## `test_polygons/`

Polígonos de prueba en GeoJSON, cada uno con su resultado esperado en `expected.json`. Ver `test_polygons/README.md`.
