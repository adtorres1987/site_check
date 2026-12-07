# Fase 1 · MVP en QGIS — post de LinkedIn

## Versión en español

Mismo terreno, mismo código, dos versiones de PROJ… y dos resultados distintos.

Site Check cruza el polígono de un terreno con las zonas de riesgo de incendio de CAL FIRE y de inundación de FEMA, y entrega un PDF con el % afectado, la fuente y la fecha de cada dato. Empiezo por el condado de San Bernardino.

En esta fase construí el MVP dentro de QGIS: un núcleo en Python que calcula las áreas en EPSG:3310, un algoritmo de Processing (caja de herramientas y qgis_process) y un reporte PDF con mapa, tabla y avisos legales. 4 de 4 parcelas reales coinciden con los visores oficiales. En una, el visor de CAL FIRE dice "High" porque solo mira el centro del terreno; Site Check muestra que el 37 % está en Very High.

El aprendizaje: en QGIS los porcentajes diferían hasta 0.03 puntos de mis tests. PROJ 9.7 y 9.8 elegían transformaciones distintas entre WGS84 y NAD83, a 12 cm una de otra. Fijé la transformación y dejé un test que la vigila. Hoy Mac y Windows, con distintas versiones de PROJ, dan los mismos porcentajes al centésimo.

Próxima fase: QGIS Server, una API con FastAPI y una web con Next.js y MapLibre.

¿Alguna vez una actualización de librería te cambió un resultado sin avisar?

#GIS #QGIS #Python #OpenData #California

## English version

Same parcel, same code, two versions of PROJ… and two different answers.

I'm building Site Check: it overlays a parcel polygon on CAL FIRE fire hazard zones and FEMA flood zones and produces a PDF with the percentage affected, plus the source and date of every dataset. I'm starting with San Bernardino County, CA.

In this phase I built the MVP inside QGIS: a Python core that measures areas in EPSG:3310, a Processing algorithm (toolbox and qgis_process) and a PDF report with a map, a results table and the legal notices. I tested it on 4 real parcels and all of them match the official viewers. For one, the CAL FIRE viewer says "High" because it only checks the parcel's center; Site Check shows that 37% of it is Very High.

The lesson: inside QGIS, the percentages were up to 0.03 points off from my tests. PROJ 9.7 and 9.8 picked different WGS84-to-NAD83 transformations, 12 cm apart. I pinned the transformation and added a test that guards it. Now Mac and Windows, on different PROJ versions, give the same percentages to the hundredth.

Next phase: the same core behind QGIS Server, a FastAPI API and a Next.js + MapLibre web app.

Has a library update ever changed one of your results without telling you?

#GIS #QGIS #Python #OpenData #California

## Notas para publicar

- Imagen: [`fase-1-mvp-qgis.png`](fase-1-mvp-qgis.png) (2550 × 2550, cuadrada), recorte del PDF de Site Check para la parcela 029829534: encabezado, los tres mapas con su leyenda (SRA High 62.84 % / Very High 37.16 %, LRA No data, NFHL X) y la tabla de SRA. Segunda imagen opcional: la captura del visor de OSFM que dice "High" para el centro de la misma parcela, para mostrar el contraste del post.
- Datos usados en el post (verificados en el Registro de progreso):
  - 4 de 4 parcelas reales coinciden con el FHSZ Viewer de OSFM y el Flood Map Service Center de FEMA: 029714119 (LRA High, X), 029829205 (SRA Very High, X), 029829220 (SRA Very High, X), 029829534 (SRA High, X). Revisión de David, 2026-12-07.
  - 029829534: el visor de OSFM dice "The geographic center of this parcel is located in a High Fire Hazard Severity Zone"; Site Check da SRA High 62.84 % / Very High 37.16 % (el post redondea a 37 %).
  - Diferencia de hasta 0.03 puntos (NFHL D 72.44 frente a 72.47) en entradas EPSG:4326: PROJ 9.7.1 (QGIS 4.0.3) elegía "NAD83 to WGS 84 (54)" y PROJ 9.8 la (1), con 12 cm de desplazamiento. Corregido con un desplazamiento de datum nulo fijo (commit `7af2100`) y el test `test_wgs84_input_uses_a_null_datum_shift_to_nad83`.
  - Mac (QGIS 4.0.3, PROJ 9.7.1) y Windows (QGIS 4.4.0, PROJ 9.8.1): porcentajes idénticos al centésimo en las 4 parcelas (2026-12-07).
  - El algoritmo corre desde la caja de herramientas y desde `qgis_process run sitecheck:analyzesite` (criterio 2 de la puerta).
- Revisar antes de publicar: los APN son datos públicos del condado (sin dueño ni dirección), pero si prefieres, recorta el número de APN de la imagen.
