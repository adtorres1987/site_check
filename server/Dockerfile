# QGIS Server 4.4 con el servicio SITECHECK.
# Construir desde la raíz del repositorio:
#   docker build --platform linux/amd64 -f server/Dockerfile -t site-check-server .
# Los datos de referencia se montan en /data/reference (solo lectura).
#
# La imagen oficial solo existe para amd64; en Apple Silicon corre emulada.
FROM qgis/qgis-server:4.4

# Mismas versiones que trae QGIS 4.0.3 en Mac: shapely 2.1.2, pyogrio 0.12.1
# (pyproj 3.7.2 y PROJ 9.7.1 ya vienen en la imagen).
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3-shapely python3-pyogrio \
    && rm -rf /var/lib/apt/lists/*

COPY core/site_check_core /opt/site_check/site_check_core
COPY server/site_check_server /io/plugins/site_check_server
COPY server/start.sh /usr/local/bin/site-check-start.sh
COPY server/sitecheck.qgs /opt/site_check/sitecheck.qgs

# QGIS Server exige un proyecto aunque SITECHECK no lo use: este evita pedir MAP.
ENV PYTHONPATH=/opt/site_check \
    SITE_CHECK_REFERENCE_DIR=/data/reference \
    QGIS_PROJECT_FILE=/opt/site_check/sitecheck.qgs

CMD ["/usr/local/bin/site-check-start.sh"]
