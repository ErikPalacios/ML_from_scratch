#!/usr/bin/env bash
# Lleva a la Jetson los scripts de la estación 6: jetson/ con caso.env a ~/dojo/offline/, la decisión de la estación 5
# (entrada/estacion5/decision.json → decision-b5.json: el docker run de la banda parte de ahí), la URL del receptor
# (~/dojo-b6/receptor.url) y la etiqueta de la imagen (~/dojo-b6/imagen.txt). El token NO va aquí (mac/token.sh --llevar) y la
# imagen tampoco (mac/subir.sh + jetson/jalar.sh). Segundos.
#   bash mac/llevar.sh                   # a jetson-dojo (HOST_SSH de caso.env)
#   bash mac/llevar.sh --local /tmp/d    # sin Jetson: arma la carpeta ~/dojo de la Jetson en tu Mac (las pruebas)
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
B6="${DOJO_B6:-$HOME/dojo-b6}"; LOCAL=""
while [ $# -gt 0 ]; do case "$1" in --local) LOCAL="${2:?--local pide una carpeta}"; shift 2;; *) echo "no entiendo «$1»"; exit 2;; esac; done
HOST="${DOJO_HOST:-$(leer HOST_SSH)}"
DEC="$KIT/entrada/estacion5/decision.json"
[ -f "$DEC" ] || { echo "✗ falta $DEC: cópiala de la estación 5 (su decision.json)"; exit 1; }
ESQ="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("esquema"))' "$DEC")"
[ "$ESQ" = "borde/contenedor v1" ] || { echo "✗ $DEC no es la decisión de la estación 5 (esquema «$ESQ»)"; exit 1; }
[ -f "$B6/receptor.url" ] || { echo "✗ falta $B6/receptor.url: bash mac/receptor.sh arrancar"; exit 1; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
C="$TMP/offline"; mkdir -p "$C/capturas"
cp "$KIT"/jetson/*.sh "$KIT/caso.env" "$C/"
cp "$DEC" "$C/decision-b5.json"
cp "$B6/receptor.url" "$C/receptor.url"
[ -f "$B6/imagen.txt" ] && cp "$B6/imagen.txt" "$C/imagen.txt"
echo "== lo que viaja: $(du -sh "$C" | cut -f1), $(find "$C" -type f | wc -l | tr -d ' ') archivos · receptor $(cat "$C/receptor.url") · imagen $(cat "$C/imagen.txt" 2>/dev/null || echo '(todavía no: jalar.sh la deja)')"
if [ -n "$LOCAL" ]; then
  mkdir -p "$LOCAL"; COPYFILE_DISABLE=1 tar -C "$TMP" -cf - offline | tar -C "$LOCAL" -xf -
  echo "✓ en $LOCAL/offline (sin Jetson)"
else
  COPYFILE_DISABLE=1 tar -C "$TMP" -czf - offline | ssh "$HOST" 'mkdir -p ~/dojo && tar -xzf - -C ~/dojo && ls ~/dojo/offline'
  echo "✓ en $HOST:~/dojo/offline/"
fi
