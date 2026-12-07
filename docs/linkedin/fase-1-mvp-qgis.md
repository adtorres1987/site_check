# Fase 1 · MVP en QGIS — post de LinkedIn

## Versión en español

Mismo terreno, mismo código, dos versiones de PROJ… y dos resultados distintos.

Site Check cruza el polígono de un terreno con las zonas de riesgo de incendio de CAL FIRE y de inundación de FEMA, y entrega un PDF con el % de área afectada y la fuente y la fecha de cada dato. Empiezo por el condado de San Bernardino.

En esta fase construí el MVP dentro de QGIS: un núcleo en Python que calcula las intersecciones en California Albers (EPSG:3310), un algoritmo de Processing que corre desde la caja de herramientas y desde qgis_process, y un reporte PDF con mapa, tabla y avisos legales. Lo probé con parcelas reales: 3 de 3 coinciden con los visores oficiales de CAL FIRE y FEMA.

El aprendizaje: en QGIS los porcentajes diferían hasta 0.03 puntos de mis tests. PROJ 9.7 y 9.8 elegían transformaciones diferentes entre WGS84 y NAD83, con 12 cm de diferencia. Fijé la transformación de forma explícita y dejé un test que lo vigila. Hoy Mac y Windows, con versiones distintas de QGIS y PROJ, dan los mismos porcentajes al centésimo.

Próxima fase: el mismo núcleo detrás de QGIS Server, una API con FastAPI y una web con Next.js y MapLibre.

¿Alguna vez una actualización de librería te cambió un resultado sin avisar?

#GIS #QGIS #Python #OpenData #California

## English version

Same parcel, same code, two versions of PROJ… and two different answers.

I'm building Site Check: it overlays a parcel polygon on CAL FIRE fire hazard zones and FEMA flood zones and produces a PDF with the percentage affected, plus the source and date of every dataset. I'm starting with San Bernardino County, CA.

In this phase I built the MVP inside QGIS: a Python core that computes the intersections in California Albers (EPSG:3310), a Processing algorithm that runs from the toolbox and from qgis_process, and a PDF report with a map, a results table and the legal notices. I tested it on real parcels: 3 out of 3 match the official CAL FIRE and FEMA viewers.

The lesson: inside QGIS, the percentages were up to 0.03 points off from my tests. PROJ 9.7 and 9.8 picked different WGS84-to-NAD83 transformations, 12 cm apart. I pinned the transformation explicitly and added a test that guards it. Now Mac and Windows, on different QGIS and PROJ versions, give the same percentages to the hundredth.

Next phase: the same core behind QGIS Server, a FastAPI API and a Next.js + MapLibre web app.

Has a library update ever changed one of your results without telling you?

#GIS #QGIS #Python #OpenData #California

## Notas para publicar

- Imagen sugerida: la página del PDF de la parcela 029829534 (SRA High 62.84 % / Very High 37.16 %, con los dos colores en el mapa) junto a una captura del diálogo "Site check (hazard overlay)" en QGIS. Alternativa: la misma parcela en QGIS sobre `fhsz_sra` con un mapa base de OSM.
- Datos usados en el post (verificados en el Registro de progreso):
  - 3 de 3 parcelas reales coinciden con el FHSZ Viewer de OSFM y el Flood Map Service Center de FEMA: 029714119 (LRA High, X), 029829205 (SRA Very High, X), 029829220 (SRA Very High, X). Revisión de David, 2026-12-07.
  - Diferencia de hasta 0.03 puntos (NFHL D 72.44 frente a 72.47) en entradas EPSG:4326: PROJ 9.7.1 (QGIS 4.0.3) elegía "NAD83 to WGS 84 (54)" y PROJ 9.8 la (1), con 12 cm de desplazamiento. Corregido con un desplazamiento de datum nulo fijo (commit `7af2100`) y el test `test_wgs84_input_uses_a_null_datum_shift_to_nad83`.
  - Mac (QGIS 4.0.3, PROJ 9.7.1) y Windows (QGIS 4.4.0, PROJ 9.8.1): porcentajes idénticos al centésimo en las 4 parcelas (2026-12-07).
  - El algoritmo corre desde la caja de herramientas y desde `qgis_process run sitecheck:analyzesite` (criterio 2 de la puerta).
- Revisar antes de publicar: los APN son datos públicos del condado (sin dueño ni dirección), pero si prefieres, recorta el número de APN de la imagen.
