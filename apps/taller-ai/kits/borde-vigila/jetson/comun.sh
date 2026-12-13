# shellcheck shell=bash disable=SC2034
# Lo que comparten los scripts de la estación 8 en la Jetson (se cargan con «source»). No se toca.
# En la Jetson viven en ~/dojo/vigila/ (mac/llevar.sh los deja); las estaciones 6 y 7 siguen en ~/dojo/offline y ~/dojo/ota.
# Las pruebas de tu Mac cambian todo con DOJO_* (DOJO_OTA_DIR, DOJO_CAPTURAS, DOJO_CONTENEDOR_BANDA…): nunca la banda de verdad.
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CASO="$AQUI/caso.env"; [ -f "$CASO" ] || CASO="$AQUI/../caso.env"     # en la Jetson junto a los scripts; en el kit, uno arriba
OTA_DIR="${DOJO_OTA_DIR:-$AQUI/../ota}"                              # los scripts de la estación 7 (servicio.sh, ota.sh)
val() { grep -E "^$1=" "$CASO" | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//' | tr -d ' \r'; }
IMG="${DOJO_IMAGEN_COMPLETA:-$(cat "$AQUI/imagen.txt" 2>/dev/null)}"
CB="${DOJO_CONTENEDOR_BANDA:-$(val CONTENEDOR_BANDA)}"
CE="${DOJO_CONTENEDOR_ENVIADOR:-$(val CONTENEDOR_ENVIADOR)}"
VOL_DATOS="${DOJO_VOLUMEN_DATOS:-$(val VOLUMEN_DATOS)}"
CAPT="${DOJO_CAPTURAS:-$AQUI/capturas}"; mkdir -p "$CAPT"
fecha() { date +%Y-%m-%dT%H:%M:%S%z; }
ahora() { python3 -c 'import time; print("%.2f" % time.time())'; }
resta() { python3 -c "print('%.1f' % ($1 - $2))"; }
cabecera() { echo "# $1 | $2 v1 | $(fecha) | host $(hostname)"; echo; }
salida() { local s="$CAPT/$1.txt" n=2; while [ -f "$s" ]; do s="$CAPT/$1-$n.txt"; n=$((n + 1)); done; echo "$s"; }
