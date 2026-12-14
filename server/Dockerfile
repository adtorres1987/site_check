# QGIS Server 4.4 con el servicio SITECHECK.
# Se construye y arranca con docker-compose.yml desde la raíz del repositorio
# (`docker compose up -d --build`), que monta los datos en /data/reference (solo lectura).
#
# La imagen oficial solo existe para amd64; en Apple Silicon corre emulada.
# Fijada por digest: cambiar de imagen es una decisión explícita (docker pull + nuevo digest).
FROM qgis/qgis-server:4.4@sha256:94f0e5132aa2d5146d1784b496cebf5f2304cc5484e2b82a73094e5d3c400ff9

# Mismas versiones que trae QGIS 4.0.3 en Mac: shapely 2.1.2, pyogrio 0.12.1
# (pyproj 3.7.2 y PROJ 9.7.1 ya vienen en la imagen).
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3-shapely python3-pyogrio \
    && rm -rf /var/lib/apt/lists/*

COPY core/site_check_core /opt/site_check/site_check_core
COPY server/site_check_server /io/plugins/site_check_server
COPY server/start.sh /usr/local/bin/site-check-start.sh
COPY server/healthcheck.sh /usr/local/bin/site-check-healthcheck.sh
COPY server/sitecheck.qgs /opt/site_check/sitecheck.qgs
COPY server/nginx/site-check.conf /etc/nginx/qgis.d/site-check.conf
# Polígono que usa el healthcheck de docker-compose.yml.
COPY data/test_polygons/inside_very_high.geojson /opt/site_check/healthcheck.geojson

# QGIS Server exige un proyecto aunque SITECHECK no lo use: este evita pedir MAP.
ENV PYTHONPATH=/opt/site_check \
    SITE_CHECK_REFERENCE_DIR=/data/reference \
    QGIS_PROJECT_FILE=/opt/site_check/sitecheck.qgs

CMD ["/usr/local/bin/site-check-start.sh"]
