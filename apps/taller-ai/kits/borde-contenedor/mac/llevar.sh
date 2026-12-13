#!/usr/bin/env bash
# Lleva a la Jetson los scripts de la estación 5: jetson/ con caso.env a ~/dojo/contenedor/ y la decisión de la estación 4
# (entrada/estacion4/decision.json → ~/dojo/contenedor/decision-b4.json: el límite de memoria parte de lo que dejó libre).
# La imagen NO va aquí: va con mac/mandar.sh (sin registro) o con el registro (mac/registro.sh + jetson/jalar.sh). Segundos.
#   bash mac/llevar.sh                   # a jetson-dojo (HOST_SSH de caso.env)
#   bash mac/llevar.sh --local /tmp/d    # sin Jetson: arma la carpeta ~/dojo de la Jetson en tu Mac
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
LOCAL=""
while [ $# -gt 0 ]; do case "$1" in --local) LOCAL="${2:?--local pide una carpeta}"; shift 2;; *) echo "no entiendo «$1»"; exit 2;; esac; done
HOST="$(leer HOST_SSH)"
DEC="$KIT/entrada/estacion4/decision.json"
[ -f "$DEC" ] || { echo "✗ falta $DEC: cópiala de la estación 4 (~/dojo-b4/decision.json)"; exit 1; }
ESQ="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("esquema"))' "$DEC")"
[ "$ESQ" = "borde/memoria v1" ] || { echo "✗ $DEC no es la decisión de la estación 4 (esquema «$ESQ»)"; exit 1; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
C="$TMP/contenedor"; mkdir -p "$C/capturas"
cp "$KIT"/jetson/*.py "$KIT"/jetson/*.sh "$KIT/caso.env" "$C/"
cp "$DEC" "$C/decision-b4.json"
echo "== lo que viaja: $(du -sh "$C" | cut -f1), $(find "$C" -type f | wc -l | tr -d ' ') archivos"
if [ -n "$LOCAL" ]; then
  mkdir -p "$LOCAL"; COPYFILE_DISABLE=1 tar -C "$TMP" -cf - contenedor | tar -C "$LOCAL" -xf -
  echo "✓ en $LOCAL/contenedor (sin Jetson)"
else
  COPYFILE_DISABLE=1 tar -C "$TMP" -czf - contenedor | ssh "$HOST" 'mkdir -p ~/dojo && tar -xzf - -C ~/dojo && ls ~/dojo/contenedor'
  ssh "$HOST" 'test -f ~/dojo/camara/camara.py' && echo "✓ en $HOST:~/dojo/contenedor/ · la estación 3 está en ~/dojo/camara/" \
    || echo "! en $HOST no está ~/dojo/camara/camara.py: sobrecosto.sh la necesita para correr la banda FUERA del contenedor"
fi
