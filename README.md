# Site Check

Dibuja o sube un polígono (un terreno o un área de proyecto) y Site Check lo cruza con capas públicas de riesgo. Devuelve el **% de área afectada** por cada capa, junto con la fuente y la fecha de cada dato.

- **Región inicial:** condado de San Bernardino, CA.
- **Capas del MVP:** zonas de riesgo de incendio de CAL FIRE (FHSZ, en SRA y LRA) y zonas de inundación de FEMA (NFHL, solo datos *effective*).
- **Interfaces:** un único núcleo en Python (`core/site_check_core`) para QGIS Desktop, QGIS Server y la web.

El plan por fases está en [PLAN.md](PLAN.md).

## Puesta en marcha

Requiere Python 3.12 o superior (QGIS 4 incluye Python 3.12).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
```

## Datos de referencia

Los GeoPackage de `data/reference/` no se suben a git. Se generan así:

```bash
python scripts/fetch_reference.py            # o --out-dir <carpeta>
```

Ver [data/README.md](data/README.md) para conocer las fuentes y el formato de `manifest.json`.

## Calidad

```bash
ruff check . && ruff format --check .
mypy core scripts         # --strict en core/
pytest                    # no usa la red
```

## Estructura

| Carpeta | Contenido |
|---|---|
| `core/` | `site_check_core`: lógica pura, sin UI ni HTTP |
| `scripts/` | Ingesta de capas de referencia |
| `qgis_plugin/` | Processing Provider para QGIS Desktop (Fase 1) |
| `server/` | Extensión GEOAPI de QGIS Server + Docker (Fase 2) |
| `web/` | FastAPI (`api/`) + Next.js y MapLibre (`app/`) (Fase 2) |
| `data/test_polygons/` | Polígonos de prueba con su resultado esperado |
| `docs/linkedin/` | Un post por fase cerrada |
