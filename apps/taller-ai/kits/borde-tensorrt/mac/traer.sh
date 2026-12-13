#!/usr/bin/env bash
# Trae las capturas de la Jetson a entrada/ (capacidades, preparar, construir-*, medir-*, evaluar-*). Segundos. En tu Mac.
#   bash mac/traer.sh                  # de jetson-dojo:~/dojo/tensorrt/capturas/
#   bash mac/traer.sh --local /tmp/dojo  # de una carpeta (la que armó llevar.sh --local)
# La que ya estaba en entrada/ con el mismo nombre se mueve a entrada/anteriores/<nombre>-<fecha>.txt: nunca se borra.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
HOST="$(leer HOST_SSH)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
if [ "${1:-}" = "--local" ]; then
  cp "${2:?--local pide una carpeta}"/tensorrt/capturas/*.txt "$TMP/"
else
  scp -q "$HOST:dojo/tensorrt/capturas/*.txt" "$TMP/"
fi
mkdir -p "$KIT/entrada/anteriores"
SELLO="$(date +%Y%m%d-%H%M%S)"
for f in "$TMP"/*.txt; do
  n="$(basename "$f")"
  if [ -f "$KIT/entrada/$n" ]; then mv "$KIT/entrada/$n" "$KIT/entrada/anteriores/${n%.txt}-$SELLO.txt"; fi
  mv "$f" "$KIT/entrada/$n"
  printf '%-22s %s · %s\n' "$n" "$(head -1 "$KIT/entrada/$n" | cut -d'|' -f1,3 | cut -c1-40)" "$(grep -q '^### fin' "$KIT/entrada/$n" && echo completa || echo 'SIN ### fin: se cortó')"
done
echo "✓ en entrada/ (las anteriores, en entrada/anteriores/)"
