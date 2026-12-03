# Polígonos de prueba

Cinco casos con su resultado esperado en `expected.json`. Los porcentajes los calcula `python scripts/compute_expected.py` con GeoPandas, **sin usar `site_check_core`**, para poder validar el núcleo en la Fase 1. Se miden en EPSG:3310 contra las capas de `data/reference/` (ver `data/reference/manifest.json` para la fecha de descarga).

Todos los cuadrados miden 400 × 400 m (16 ha) en EPSG:3310.

| Archivo | Ubicación aprox. (lon, lat) | Cómo se eligió | Resultado esperado |
|---|---|---|---|
| `inside_very_high.geojson` | -117.2058, 34.2564 (San Bernardino Mountains) | Centro del círculo inscrito más grande (r ≈ 1,787 m) del polígono Very High más grande de SRA | SRA Very High 100 %; NFHL D 72.47 % + X 27.53 % |
| `outside_all_layers.geojson` | -115.7087, 35.7986 (borde norte del condado) | Mayor hueco del condado sin FHSZ ni NFHL (8.8 km², r ≈ 898 m) | Ninguna capa |
| `border_high_very_high.geojson` | -117.3922, 34.3796 | Punto sobre el borde compartido High / Very High de SRA, con el cuadrado cubierto al 100 % por ambas | SRA High 50 % + Very High 50 %; NFHL D 100 % |
| `inside_very_high_epsg2229.geojson` | igual que `inside_very_high` | El mismo cuadrado, guardado en EPSG:2229 (State Plane V, pies) | Igual que `inside_very_high` |
| `invalid_self_intersection.geojson` | igual que `inside_very_high` | Moño (bowtie) con auto-intersección | `InvalidGeometryError` |

## Notas

- **NFHL cubre casi todo el condado** (52,051 de 52,073 km²): la mayor parte del desierto está en la zona D (riesgo no determinado). Por eso un polígono "sin inundación" casi nunca queda fuera de NFHL; solo cae en zonas X o D.
- **El hueco de `outside_all_layers` es falta de datos, no ausencia de riesgo.** El reporte debe decir "sin datos" en esos casos, no "0 % de riesgo".
- **El borde de `border_high_very_high` da exactamente 50/50**, lo que sugiere un tramo recto (probablemente una línea de sección del catastro). Conviene confirmarlo visualmente.

## Revisión manual en QGIS (puerta de la Fase 0)

Para cada caso con resultado numérico:

1. Abrir el GeoJSON y las capas de `data/reference/` con el proyecto en EPSG:3310.
2. Ejecutar *Vector → Geoprocessing → Intersection* (polígono × capa).
3. Calcular `$area` en la tabla del resultado y sumarla por clase (`FHSZ_Description` o `FLD_ZONE`).
4. Comparar con `expected.json`: la diferencia debe ser ≤ `tolerance_pct` (1 %).
5. Abrir `invalid_self_intersection.geojson` y confirmar con *Check validity* que es inválido.

Anotar el resultado en el Registro de progreso de `PLAN.md`.
