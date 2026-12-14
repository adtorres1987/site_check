# Phase 1 · MVP in QGIS — LinkedIn post

## Spanish version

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

## Publishing notes

- Image: [`fase-1-mvp-qgis.png`](fase-1-mvp-qgis.png) (2550 × 2550, square), a crop of the Site Check PDF for parcel 029829534: header, the three maps with their legend (SRA High 62.84 % / Very High 37.16 %, LRA No data, NFHL X) and the SRA table. Optional second image: the screenshot of the OSFM viewer that says "High" for the center of the same parcel, to show the contrast in the post.
- Data used in the post (checked in the Progress log):
  - 4 of 4 real parcels match the OSFM FHSZ Viewer and FEMA's Flood Map Service Center: 029714119 (LRA High, X), 029829205 (SRA Very High, X), 029829220 (SRA Very High, X), 029829534 (SRA High, X). David's review, 2026-12-07.
  - 029829534: the OSFM viewer says "The geographic center of this parcel is located in a High Fire Hazard Severity Zone"; Site Check gives SRA High 62.84 % / Very High 37.16 % (the post rounds it to 37 %).
  - Difference of up to 0.03 points (NFHL D 72.44 against 72.47) for EPSG:4326 inputs: PROJ 9.7.1 (QGIS 4.0.3) picked "NAD83 to WGS 84 (54)" and PROJ 9.8 picked (1), 12 cm apart. Fixed with a pinned null datum shift (commit `7af2100`) and the test `test_wgs84_input_uses_a_null_datum_shift_to_nad83`.
  - Mac (QGIS 4.0.3, PROJ 9.7.1) and Windows (QGIS 4.4.0, PROJ 9.8.1): identical percentages to the hundredth on the 4 parcels (2026-12-07).
  - The algorithm runs from the toolbox and from `qgis_process run sitecheck:analyzesite` (gate criterion 2).
- Check before publishing: the APNs are public county data (no owner or address), but if you prefer, crop the APN number out of the image.
