#!/usr/bin/env bash
# Trae las capturas de la Jetson a entrada/ (probar-camara y correr-*) y los cuadros a entrada/cuadros/. Segundos. En tu Mac.
#   bash mac/traer.sh                    # de jetson-dojo:~/dojo/camara/
#   bash mac/traer.sh --local /tmp/d     # de una carpeta (la que armó llevar.sh --local)
# La que ya estaba en entrada/ con el mismo nombre se mueve a entrada/anteriores/<nombre>-<fecha>.txt: nunca se borra.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
HOST="$(leer HOST_SSH)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/cuadros"
if [ "${1:-}" = "--local" ]; then
  O="${2:?--local pide una carpeta}/camara"
  cp "$O"/capturas/*.txt "$TMP/"
  cp "$O"/capturas/*.jpg "$O"/cuadros/*.jpg "$TMP/cuadros/" 2>/dev/null || true
else
  scp -q "$HOST:dojo/camara/capturas/*.txt" "$TMP/"
  scp -q "$HOST:dojo/camara/capturas/*.jpg" "$HOST:dojo/camara/cuadros/*.jpg" "$TMP/cuadros/" 2>/dev/null || true
fi
mkdir -p "$KIT/entrada/anteriores" "$KIT/entrada/cuadros"
SELLO="$(date +%Y%m%d-%H%M%S)"
for f in "$TMP"/*.txt; do
  n="$(basename "$f")"
  if [ -f "$KIT/entrada/$n" ]; then mv "$KIT/entrada/$n" "$KIT/entrada/anteriores/${n%.txt}-$SELLO.txt"; fi
  mv "$f" "$KIT/entrada/$n"
  printf '%-24s %s · %s\n' "$n" "$(head -1 "$KIT/entrada/$n" | cut -d'|' -f1,3,4 | cut -c1-44)" "$(grep -q '^### fin' "$KIT/entrada/$n" && echo completa || echo 'SIN ### fin: se cortó')"
done
N="$(ls "$TMP"/cuadros/*.jpg 2>/dev/null | wc -l | tr -d ' ')"
[ "$N" = 0 ] || { mv "$TMP"/cuadros/*.jpg "$KIT/entrada/cuadros/"; echo "$N cuadros → entrada/cuadros/ (ábrelos: open entrada/cuadros)"; }
echo "✓ en entrada/ (las anteriores, en entrada/anteriores/)"
