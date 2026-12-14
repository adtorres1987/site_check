# Phase 0 · Base — LinkedIn post

## Spanish version

El primer servicio "oficial" de riesgo de incendio en California que encontré seguía mostrando mapas de 2007.

Estoy construyendo Site Check: subes el polígono de un terreno y te dice qué porcentaje cae en zonas de riesgo de incendio (CAL FIRE) o de inundación (FEMA), con la fuente y la fecha de cada dato. Empiezo por el condado de San Bernardino.

Esta primera fase fue la base: un script en Python que descarga las capas oficiales, las recorta al condado (52,073 km²) y registra la fuente, la fecha y el CRS de cada una; cinco polígonos de prueba cuyo resultado esperado coincidió con QGIS en 12 de 12 comprobaciones; y 26 tests que corren con ruff, mypy y GitHub Actions.

El aprendizaje: que un servicio sea público y del gobierno no garantiza que esté vigente. El servicio estatal mostraba las zonas de 2007. Busqué las capas que publica la propia CAL FIRE y verifiqué en sus metadatos la fecha de cada mapa: SRA vigente desde abril de 2024 y LRA recomendada de marzo de 2025. Ahora el manifiesto de datos guarda si cada capa está adoptada, recomendada o vigente.

Próxima fase: el motor de intersección y un plugin de QGIS que genere el reporte en PDF.

¿Cómo compruebas tú que los datos públicos que usas siguen vigentes?

#GIS #QGIS #Python #OpenData #California

## English version

The first "official" California fire-risk service I found was still serving maps from 2007.

I'm building Site Check: upload a parcel polygon and it tells you what percentage falls in CAL FIRE fire hazard zones or FEMA flood zones, with the source and date of every dataset. I'm starting with San Bernardino County.

This first phase was the foundation: a Python script that downloads the official layers, clips them to the county (52,073 km²) and records each layer's source, date and CRS; five test polygons whose expected results matched QGIS in 12 out of 12 checks; and 26 tests running with ruff, mypy and GitHub Actions.

The lesson: a public government service is not necessarily a current one. The statewide service showed the 2007 zones. I tracked down the layers CAL FIRE itself publishes and checked each map's date in its metadata: SRA in effect since April 2024 and the recommended LRA map from March 2025. The data manifest now records whether each layer is adopted, recommended or effective.

Next phase: the overlay engine and a QGIS plugin that produces a PDF report.

How do you check that the public data you rely on is still current?

#GIS #QGIS #Python #OpenData #California

## Publishing notes

- Image: [`fase-0-base.png`](fase-0-base.png), exported from a QGIS Print Layout. It shows `border_high_very_high` over `fhsz_sra` (Moderate, High and Very High) on an OSM basemap, with a legend, the title "One parcel, two fire-risk levels: 50% High · 50% Very High" and the OSM and CAL FIRE credits. Optional second image: the Python console with the 12 `OK` lines.
- Data used in the post (checked in the Progress log):
  - County area: 52,073 km² (TIGERweb boundary, in EPSG:3310).
  - 5 test polygons; 12/12 checks match QGIS 4.0.3 (David's review, 2026-12-03).
  - 26 tests passing with ruff, mypy and pytest; GitHub Actions CI green (commit `6e4f71d`).
  - The `services.gis.ca.gov` service shows the layers "State Responsibility Areas (2007)" and "Local Responsibility Areas (2011)".
  - SRA: map dated Sept 29, 2023, in effect since April 1, 2024. LRA: recommended map dated March 24, 2025 (CAL FIRE service metadata).
- Check before publishing: the hook says "2007 maps". The state service also has a 2011 LRA layer; the SRA one is from 2007.
