#!/bin/bash
# Docker healthcheck with restart: it analyzes the test polygon and, after
# MAX_FAILURES failures in a row, kills the QGIS Server process. With `init: true`
# in docker-compose.yml, the container exits and `restart: unless-stopped` brings it
# back up. Docker on its own does not restart an "unhealthy" container.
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
