# Phase 2 · Server + web — LinkedIn post

## Spanish version

Un solo GeoJSON mal formado colgaba mi servidor para todos.

Site Check cruza el polígono de un terreno con las zonas de riesgo de incendio de CAL FIRE y de inundación de FEMA, y entrega un PDF con el % afectado, la fuente y la fecha de cada dato. Empiezo por el condado de San Bernardino.

En esta fase llevé el mismo núcleo de Python a QGIS Server, a una API con FastAPI y a una web con Next.js y MapLibre. Desktop, servidor y web dan los mismos porcentajes para los 5 polígonos de prueba, y la API responde en menos de 0.1 s. Tres personas externas la probaron y sus comentarios dieron cinco mejoras: buscador por dirección, nombre de la ciudad, elegir entre varias parcelas, una guía de GeoJSON y una nota sobre las dos capas de fuego.

El aprendizaje: QGIS Server corre un solo proceso y una excepción de Python sin capturar lo colgaba. Docker no reinicia un contenedor "unhealthy". Ahora cada error devuelve un JSON claro y un healthcheck mata el proceso tras 3 fallos seguidos para que Docker lo reinicie. Lo congelé a propósito y volvió solo en menos de 2 minutos.

Próxima fase: PostGIS, cuentas de usuario y más capas.

¿Cómo evitas que un solo error tumbe todo tu servicio?

#GIS #QGIS #Python #FastAPI #OpenData

## English version

One malformed GeoJSON could freeze my server for every user.

Site Check overlays a parcel polygon on CAL FIRE fire hazard zones and FEMA flood zones and produces a PDF with the percentage affected, plus the source and date of every dataset. It starts with San Bernardino County, CA.

In this phase I put the same Python core behind QGIS Server (a custom service), a FastAPI API and a Next.js + MapLibre web app. Desktop, server and web give the same percentages for the 5 test polygons, and the API answers in under 0.1 s. Three outside testers tried it, and their feedback became five improvements: address search, the city name, picking one parcel out of several, a guide to getting a GeoJSON, and a note on the two fire layers.

The lesson: QGIS Server runs a single process, and one uncaught Python exception left it hanging. Docker does not restart an "unhealthy" container. Now every error returns clear JSON, and a healthcheck kills the process after 3 failures in a row so Docker brings it back. I froze it on purpose and it recovered on its own in under 2 minutes.

Next phase: PostGIS, user accounts and more data layers.

How do you keep a single error from taking down your whole service?

#GIS #QGIS #Python #FastAPI #OpenData

## Publishing notes

- Suggested image: a screenshot of the web app (`localhost:3000`) with a result on the map: the side panel with "Find an address", "City: …" and the layer cards, and the map with the zones painted. For example `data/test_polygons/border_high_very_high.geojson` (50/50 Very High and High). Optional GIF: search an address → draw the site → "Analyze site" → download the PDF. Do not show private people's addresses in the image: use a public building or a test polygon.
- Data used in the post (checked in the Progress log):
  - Same result in Desktop (`qgis_process`), QGIS Server and the API the web uses for the 5 test polygons: largest difference 5.8e-10 points; the bowtie gives the same error in all three (criterion 1, 2026-12-08; repeated on 2026-12-14 after 2.9).
  - "Under 0.1 s": API 0.02–0.04 s for 16 ha sites (criterion 2) and 0.04–0.06 s on 2026-12-14; from click to result in the web, 0.2–0.65 s.
  - 3 outside testers (a real estate agent, a non-technical person, a GIS student) reached the PDF in ~5–6 min without getting stuck; their feedback became tasks 2.6–2.10 (criterion 4, 2026-12-14).
  - The "malformed GeoJSON": a `"crs": "x"` sent straight to the SITECHECK service left QGIS Server unable to answer every following request until it was restarted by hand (audit bug, 2026-12-09, commit `2e15566`).
  - Recovery: with QGIS Server frozen with `SIGSTOP`, it restarted on its own at ~95 s and was healthy again at ~110 s (`init: true` + `server/healthcheck.sh`, 3 failures in a row).
- Check before publishing: the post presents the bug as already fixed. It has no internal URLs and no data about the testers.
