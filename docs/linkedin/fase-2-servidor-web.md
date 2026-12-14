# Fase 2 · Servidor + web — post de LinkedIn

## Versión en español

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

## Notas para publicar

- Imagen sugerida: captura de la web (`localhost:3000`) con un resultado sobre el mapa: panel lateral con "Find an address", "City: …" y las tarjetas de capas, y el mapa con las zonas pintadas. Por ejemplo `data/test_polygons/border_high_very_high.geojson` (50/50 Very High y High). GIF opcional: buscar una dirección → dibujar el terreno → "Analyze site" → descargar el PDF. Evita usar en la imagen direcciones de particulares: un edificio público o un polígono de prueba.
- Datos usados en el post (verificados en el Registro de progreso):
  - Mismo resultado en Desktop (`qgis_process`), QGIS Server y la API que usa la web para los 5 polígonos de prueba: diferencia máxima 5.8e-10 puntos; el bowtie da el mismo error en los tres (criterio 1, 2026-12-08; repetido el 2026-12-14 tras 2.9).
  - "Menos de 0.1 s": API 0.02–0.04 s en terrenos de 16 ha (criterio 2) y 0.04–0.06 s el 2026-12-14; del clic al resultado en la web, 0.2–0.65 s.
  - 3 usuarios externos (agente inmobiliario, persona sin perfil técnico, estudiante GIS) llegaron al PDF en ~5–6 min sin trabarse; sus comentarios dieron las tareas 2.6–2.10 (criterio 4, 2026-12-14).
  - El "GeoJSON mal formado": un `"crs": "x"` enviado directo al servicio SITECHECK dejaba QGIS Server sin responder a todas las peticiones siguientes hasta reiniciarlo a mano (bug de la auditoría, 2026-12-09, commit `2e15566`).
  - Recuperación: con QGIS Server congelado con `SIGSTOP`, se reinició solo a los ~95 s y volvió a estar sano a los ~110 s (`init: true` + `server/healthcheck.sh`, 3 fallos seguidos).
- Revisar antes de publicar: el post menciona el bug como ya corregido. No incluye URLs internas ni datos de los usuarios de prueba.
