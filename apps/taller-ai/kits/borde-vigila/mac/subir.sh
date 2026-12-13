#!/usr/bin/env bash
# Sube la imagen de la estación 8 a tu registro (el de la estación 5: registry:3 en el puerto 5005 de tu Mac) y deja
# entrada/subir.txt. Las capas de las estaciones 5, 6 y 7 ya están en el registro («Layer already exists»): solo sube la nueva. En tu Mac.
#   bash mac/subir.sh                         # la imagen de ~/dojo-b8/imagen.txt (la dejó construir.sh)
#   bash mac/subir.sh --etiqueta <huella>
# Después, en la Jetson: bash ~/dojo/vigila/jalar.sh <ip-de-tu-mac>:5005/dojo/banda-vigila:<huella>
set -uo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
B8="${DOJO_B8:-$HOME/dojo-b8}"; PUERTO="${DOJO_REGISTRO_PUERTO:-$(leer REGISTRO_PUERTO)}"
REG="${DOJO_REGISTRO:-dojo-b5-registro}"; REG_IMG="${DOJO_REGISTRO_IMAGEN:-$(leer REGISTRO_IMAGEN)}"
ETIQ="$(cat "$B8/imagen.txt" 2>/dev/null)"
[ "${1:-}" = "--etiqueta" ] && ETIQ="${DOJO_IMAGEN:-$(leer IMAGEN)}:${2:?--etiqueta pide la huella}"
[ -n "$ETIQ" ] && docker image inspect "$ETIQ" > /dev/null 2>&1 || { echo "✗ no está la imagen «$ETIQ»: bash mac/construir.sh"; exit 1; }
DEST="localhost:$PUERTO/$(leer IMAGEN):${ETIQ##*:}"
if [ "$(docker inspect -f '{{.State.Running}}' "$REG" 2>/dev/null)" != true ]; then
  docker rm -f "$REG" > /dev/null 2>&1
  docker run -d --name "$REG" -p "$PUERTO:5000" -v "$REG:/var/lib/registry" "$REG_IMG" > /dev/null || exit 1
  for _ in 1 2 3 4 5 6 7 8 9 10; do curl -fs "http://localhost:$PUERTO/v2/" > /dev/null && break; sleep 0.5; done
fi
SAL="$KIT/entrada/subir.txt"; mkdir -p "$KIT/entrada"
if [ -f "$SAL" ]; then mkdir -p "$KIT/entrada/anteriores"; mv "$SAL" "$KIT/entrada/anteriores/subir-$(date +%Y%m%d-%H%M%S).txt"; fi
ahora() { python3 -c 'import time; print("%.2f" % time.time())'; }
{
  echo "# subir | subir.sh v1 (estación 8) | $(date +%Y-%m-%dT%H:%M:%S%z) | host $(hostname -s)"
  echo
  echo "### registro"
  echo "contenedor $REG · $REG_IMG · puerto $PUERTO"
  echo "### push"
  echo "docker push $DEST"
  docker tag "$ETIQ" "$DEST"
  T0="$(ahora)"; docker push "$DEST" 2>&1 | grep -vE "Preparing|Waiting|Pushing \["; RC=${PIPESTATUS[0]}; T1="$(ahora)"
  echo "codigo $RC"
  echo "segundos $(python3 -c "print('%.2f' % ($T1 - $T0))")"
  echo "### fin"
} > "$SAL" 2>&1
grep -cE "Layer already exists" "$SAL" | sed 's/^/capas que ya estaban: /'
grep -E "Pushed$" "$SAL" | sed 's/^/subió: /'
echo "→ $SAL · en la Jetson: bash ~/dojo/vigila/jalar.sh <ip-de-tu-mac>:$PUERTO/$(leer IMAGEN):${ETIQ##*:}"
grep -q "^codigo 0" "$SAL"
