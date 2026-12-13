# Lo común de los scripts de jetson/ (se lee con «source», no se corre). Corre en la Jetson con el bash de Ubuntu 18.04 y también
# en tu Mac (bash 3.2) para las pruebas: por eso las variables DOJO_* cambian lo que en la Jetson es fijo.
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
val() { grep -E "^$1=" "$AQUI/caso.env" | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//' | tr -d ' \r'; }
IMG="${DOJO_IMAGEN_COMPLETA:-$(cat "$AQUI/imagen.txt" 2>/dev/null)}"
CB="${DOJO_CONTENEDOR_BANDA:-$(val CONTENEDOR_BANDA)}"
CE="${DOJO_CONTENEDOR_ENVIADOR:-$(val CONTENEDOR_ENVIADOR)}"
VOL_DATOS="${DOJO_VOLUMEN_DATOS:-$(val VOLUMEN_DATOS)}"
BANDA="${DOJO_BANDA:-$(val BANDA)}"
URL="${DOJO_RECEPTOR:-$(cat "$AQUI/receptor.url" 2>/dev/null)}"
TOKEN="${DOJO_TOKEN:-$AQUI/secretos/token}"
CAPT="$AQUI/capturas"; mkdir -p "$CAPT"
fecha() { date +%Y-%m-%dT%H:%M:%S%z; }
ahora() { python3 -c 'import time; print("%.2f" % time.time())'; }
resta() { python3 -c "print('%.1f' % ($1 - $2))"; }
cabecera() { echo "# $1 | $2 v1 | $(fecha) | host $(hostname)"; echo; }
# Lo que lee el buffer corre DENTRO del enviador (Python 3.6 y el SQLite de la imagen), no con el Python de la Jetson.
svc() { docker exec "$CE" python3 /opt/dojo/offline/servicio.py "$@" 2>&1; }
permisos() { stat -c %a "$1" 2>/dev/null || stat -f %Lp "$1"; }
# capturas/<nombre>.txt; si ya existe, <nombre>-2.txt, -3… (nunca se pisa una captura)
salida() { local s="$CAPT/$1.txt" n=2; while [ -f "$s" ]; do s="$CAPT/$1-$n.txt"; n=$((n + 1)); done; echo "$s"; }
