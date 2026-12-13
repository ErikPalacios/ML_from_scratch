#!/usr/bin/env bash
# Lleva a la Jetson lo de la estación 3: los scripts de jetson/ con caso.env a ~/dojo/camara/, la decisión de la estación 2
# (entrada/estacion2/decision.json → ~/dojo/camara/decision.json) y, si existe, el video de la banda con su guion
# (entrada/video/banda.mp4 y guion.csv → ~/dojo/camara/video/). Revisa por SSH que el engine de esa decisión esté en la Jetson
# con su misma huella. Corre en tu Mac (bash 3.2). Segundos (≈ 5 MB con el video).
#   bash mac/llevar.sh                   # a jetson-dojo (HOST_SSH de caso.env)
#   bash mac/llevar.sh --local /tmp/d    # sin Jetson: arma la carpeta ~/dojo de la Jetson en tu Mac (para el contenedor)
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
sha256() { if command -v sha256sum >/dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
LOCAL=""
while [ $# -gt 0 ]; do
  case "$1" in
    --local) LOCAL="${2:?--local pide una carpeta}"; shift ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
  shift
done
HOST="$(leer HOST_SSH)"
DEC="$KIT/entrada/estacion2/decision.json"
[ -f "$DEC" ] || { echo "✗ falta $DEC: cópiala de la estación 2 (~/dojo-b2/borde-tensorrt/decision.json)"; exit 1; }
for v in PREPROCESS MOTOR; do
  f="$KIT/jetson/$(echo "$v" | tr 'A-Z' 'a-z').py"
  [ "$(sha256 "$f")" = "$(leer ${v}_SHA256)" ] || { echo "✗ jetson/$(basename "$f") no es el de la estación 2 (sha256 distinto): no se manda"; exit 1; }
done
ENG="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["engine"])' "$DEC")"
ENG_SHA="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["engine_sha256"])' "$DEC")"
MUESTRA="$(python3 -c 'import json,sys; print("si" if json.load(open(sys.argv[1])).get("muestra") else "no")' "$DEC")"
echo "== la decisión de la estación 2: $ENG (sha256 ${ENG_SHA:0:16}…)$([ "$MUESTRA" = si ] && echo ' · MUESTRA del kit: trae la tuya')"

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
C="$TMP/camara"; mkdir -p "$C/video"
cp "$KIT"/jetson/*.py "$KIT"/jetson/*.sh "$KIT/caso.env" "$C/"
cp "$DEC" "$C/decision.json"
if [ -f "$KIT/entrada/video/banda.mp4" ]; then
  cp "$KIT/entrada/video/banda.mp4" "$KIT/entrada/video/guion.csv" "$C/video/"
  echo "== el video: banda.mp4 ($(du -h "$KIT/entrada/video/banda.mp4" | cut -f1)) y guion.csv"
else
  echo "== sin video (entrada/video/banda.mp4): ~/dojo-a4/.venv/bin/python mac/hacer-video.py ~/dojo-a4 entrada/video"
fi
echo "== lo que viaja: $(du -sh "$C" | cut -f1), $(find "$C" -type f | wc -l | tr -d ' ') archivos"

if [ -n "$LOCAL" ]; then
  mkdir -p "$LOCAL"
  COPYFILE_DISABLE=1 tar -C "$TMP" -cf - camara | tar -C "$LOCAL" -xf -
  E="$LOCAL/${ENG#\~/dojo/}"
  if [ -f "$E" ]; then echo "   engine en $E: $([ "$(sha256 "$E")" = "$ENG_SHA" ] && echo 'el mismo' || echo 'OTRO (no es el de decision.json)')"; else echo "   (sin Jetson: el engine no se revisa)"; fi
  echo "✓ en $LOCAL/camara (sin Jetson)"
else
  COPYFILE_DISABLE=1 tar -C "$TMP" -czf - camara | ssh "$HOST" 'mkdir -p ~/dojo && tar -xzf - -C ~/dojo && ls ~/dojo/camara'
  ALLA="$(ssh "$HOST" "sha256sum $ENG 2>/dev/null | cut -d' ' -f1")"
  if [ "$ALLA" = "$ENG_SHA" ]; then echo "✓ en $HOST:~/dojo/camara/ · el engine está allá con la misma huella"
  elif [ -z "$ALLA" ]; then echo "✗ en $HOST no existe $ENG: corre la estación 2 (construir.sh) en esa Jetson"; exit 1
  else echo "✗ el engine de $HOST no es el de decision.json (sha256 ${ALLA:0:16}…): ¿lo reconstruiste? Trae la decision.json nueva"; exit 1; fi
fi
