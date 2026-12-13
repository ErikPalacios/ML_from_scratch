#!/usr/bin/env bash
# Lleva a la Jetson lo de la estación 8: los scripts (jetson/*.sh) y caso.env a ~/dojo/vigila/ (+ imagen.txt si ya la hay). Segundos.
# En tu Mac.
#   bash mac/llevar.sh                   # a jetson-dojo:~/dojo/vigila/
#   bash mac/llevar.sh --local /tmp/d    # sin Jetson: arma ~/dojo/vigila en una carpeta de tu Mac (las pruebas)
# La imagen no viaja aquí (mac/subir.sh + jetson/jalar.sh); lo de las estaciones 6 y 7 ya está en ~/dojo/offline y ~/dojo/ota.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
B8="${DOJO_B8:-$HOME/dojo-b8}"; LOCAL=""
[ "${1:-}" = "--local" ] && LOCAL="${2:?--local pide una carpeta}"
HOST="${DOJO_HOST:-$(leer HOST_SSH)}"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
C="$TMP/vigila"; mkdir -p "$C/capturas"
cp "$KIT"/jetson/*.sh "$KIT/caso.env" "$C/"
[ -f "$B8/imagen.txt" ] && cp "$B8/imagen.txt" "$C/imagen.txt"
echo "== lo que viaja: $(find "$C" -type f | wc -l | tr -d ' ') archivos · imagen $(cat "$C/imagen.txt" 2>/dev/null || echo '(todavía no: jalar.sh la deja)')"
if [ -n "$LOCAL" ]; then
  mkdir -p "$LOCAL"; COPYFILE_DISABLE=1 tar -C "$TMP" -cf - vigila | tar -C "$LOCAL" -xf -; echo "✓ en $LOCAL/vigila (sin Jetson)"
else
  COPYFILE_DISABLE=1 tar -C "$TMP" -czf - vigila | ssh "$HOST" 'mkdir -p ~/dojo && tar -xzf - -C ~/dojo && ls ~/dojo/vigila'
  echo "✓ en $HOST:~/dojo/vigila/"
fi
