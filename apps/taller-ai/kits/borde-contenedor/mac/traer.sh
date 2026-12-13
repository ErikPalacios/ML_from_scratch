#!/usr/bin/env bash
# Trae las capturas de la estación 5 de la Jetson a entrada/ (los .txt de ~/dojo/contenedor/capturas/). Segundos. En tu Mac.
#   bash mac/traer.sh                    # de jetson-dojo:~/dojo/contenedor/capturas/
#   bash mac/traer.sh --local /tmp/d     # de una carpeta (la que armó llevar.sh --local)
# La que ya estaba en entrada/ con el mismo nombre se mueve a entrada/anteriores/<nombre>-<fecha>.txt: nunca se borra.
# No trae las capturas completas de camara.py (correr-*.txt): sus resúmenes ya van dentro de las de esta estación.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
HOST="$(leer HOST_SSH)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
if [ "${1:-}" = "--local" ]; then cp "${2:?--local pide una carpeta}"/contenedor/capturas/*.txt "$TMP/" 2>/dev/null || true
else scp -q "$HOST:dojo/contenedor/capturas/*.txt" "$TMP/" 2>/dev/null || true; fi
rm -f "$TMP"/correr-*.txt
N="$(ls "$TMP" | wc -l | tr -d ' ')"
[ "$N" = 0 ] && { echo "✗ no hay capturas allá todavía (~/dojo/contenedor/capturas/)"; exit 1; }
mkdir -p "$KIT/entrada/anteriores"
SELLO="$(date +%Y%m%d-%H%M%S)"
for f in "$TMP"/*; do
  n="$(basename "$f")"
  [ -f "$KIT/entrada/$n" ] && mv "$KIT/entrada/$n" "$KIT/entrada/anteriores/${n%.*}-$SELLO.txt"
  mv "$f" "$KIT/entrada/$n"
  printf '%-28s %s · %s\n' "$n" "$(head -1 "$KIT/entrada/$n" | cut -d'|' -f1,2 | cut -c1-40)" "$(grep -q '^### fin' "$KIT/entrada/$n" && echo completa || echo 'SIN ### fin: se cortó')"
done
echo "✓ $N archivos en entrada/ (las anteriores, en entrada/anteriores/)"
