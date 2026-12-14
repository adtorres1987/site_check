#!/bin/bash
# Starts Xvfb, nginx and QGIS Server (FastCGI on 9993).
#
# Replaces /usr/local/bin/start-xvfb-nginx.sh from the official image: that
# script waits for each process with `pidof`, which under emulation (Apple Silicon)
# never finds them because they are all called `rosetta`, so it hangs.
set -euo pipefail

rm -f /tmp/.X99-lock
/usr/bin/Xvfb :99 -ac -screen 0 1280x1024x16 +extension GLX +render -noreset >/dev/null &
nginx -e stderr
exec spawn-fcgi -n -u "${QGIS_USER:-www-data}" -g "${QGIS_USER:-www-data}" \
    -d "${HOME:-/var/lib/qgis}" -p 9993 -- /usr/lib/cgi-bin/qgis_mapserv.fcgi
