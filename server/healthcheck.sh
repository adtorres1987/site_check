#!/bin/bash
# Healthcheck de Docker con reinicio: analiza el polígono de prueba y, tras
# MAX_FAILURES fallos seguidos, mata el proceso de QGIS Server. Con `init: true`
# en docker-compose.yml, el contenedor termina y `restart: unless-stopped` lo
# vuelve a levantar. Docker por sí solo no reinicia un contenedor "unhealthy".
set -uo pipefail

MAX_FAILURES=3
REQUEST_TIMEOUT_S=8
FAILURES_FILE=/tmp/site-check-health-failures
URL="http://localhost/ows/?SERVICE=SITECHECK&REQUEST=Analyze"

if wget -q -O /dev/null -T "$REQUEST_TIMEOUT_S" -t 1 \
    --header="Content-Type: application/json" \
    --post-file=/opt/site_check/healthcheck.geojson "$URL"; then
    echo 0 > "$FAILURES_FILE"
    exit 0
fi

failures=$(( $(cat "$FAILURES_FILE" 2>/dev/null || echo 0) + 1 ))
echo "$failures" > "$FAILURES_FILE"
if (( failures >= MAX_FAILURES )); then
    echo "QGIS Server failed $failures health checks in a row; restarting it" >&2
    pkill -KILL -f qgis_mapserv.fcgi
fi
exit 1
