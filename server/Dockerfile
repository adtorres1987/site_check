# QGIS Server 4.4 with the SITECHECK service.
# Built and started with docker-compose.yml from the repository root
# (`docker compose up -d --build`), which mounts the data at /data/reference (read-only).
#
# The official image only exists for amd64; on Apple Silicon it runs emulated.
# Pinned by digest: changing the image is an explicit decision (docker pull + new digest).
FROM qgis/qgis-server:4.4@sha256:94f0e5132aa2d5146d1784b496cebf5f2304cc5484e2b82a73094e5d3c400ff9

# Same versions as QGIS 4.0.3 on Mac: shapely 2.1.2, pyogrio 0.12.1
# (pyproj 3.7.2 and PROJ 9.7.1 already come with the image).
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3-shapely python3-pyogrio \
    && rm -rf /var/lib/apt/lists/*

COPY core/site_check_core /opt/site_check/site_check_core
COPY server/site_check_server /io/plugins/site_check_server
COPY server/start.sh /usr/local/bin/site-check-start.sh
COPY server/healthcheck.sh /usr/local/bin/site-check-healthcheck.sh
COPY server/sitecheck.qgs /opt/site_check/sitecheck.qgs
COPY server/nginx/site-check.conf /etc/nginx/qgis.d/site-check.conf
# Polygon used by the healthcheck in docker-compose.yml.
COPY data/test_polygons/inside_very_high.geojson /opt/site_check/healthcheck.geojson

# QGIS Server requires a project even though SITECHECK does not use it: this one avoids passing MAP.
ENV PYTHONPATH=/opt/site_check \
    SITE_CHECK_REFERENCE_DIR=/data/reference \
    QGIS_PROJECT_FILE=/opt/site_check/sitecheck.qgs

CMD ["/usr/local/bin/site-check-start.sh"]
