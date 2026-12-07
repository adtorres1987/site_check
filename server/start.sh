#!/bin/bash
# Arranca Xvfb, nginx y QGIS Server (FastCGI en 9993).
#
# Sustituye a /usr/local/bin/start-xvfb-nginx.sh de la imagen oficial: ese
# script espera a cada proceso con `pidof`, que bajo emulación (Apple Silicon)
# nunca los encuentra porque todos se llaman `rosetta`, y se queda colgado.
set -euo pipefail

rm -f /tmp/.X99-lock
/usr/bin/Xvfb :99 -ac -screen 0 1280x1024x16 +extension GLX +render -noreset >/dev/null &
nginx -e stderr
exec spawn-fcgi -n -u "${QGIS_USER:-www-data}" -g "${QGIS_USER:-www-data}" \
    -d "${HOME:-/var/lib/qgis}" -p 9993 -- /usr/lib/cgi-bin/qgis_mapserv.fcgi
