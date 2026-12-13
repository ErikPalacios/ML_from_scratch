#!/usr/bin/env bash
# Lleva a la Jetson lo de la estación 4: los scripts de jetson/ con caso.env a ~/dojo/memoria/ y la decisión de la estación 3
# (entrada/estacion3/decision.json → ~/dojo/memoria/decision.json). Revisa por SSH que la estación 3 esté en ~/dojo/camara/ y que
# el engine que dice su decisión de la estación 2 tenga la huella de la decisión de la estación 3. Corre en tu Mac (bash 3.2).
#   bash mac/llevar.sh                   # a jetson-dojo (HOST_SSH de caso.env)
#   bash mac/llevar.sh --local /tmp/d    # sin Jetson: arma la carpeta ~/dojo de la Jetson en tu Mac (para el contenedor)
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
LOCAL=""
while [ $# -gt 0 ]; do
  case "$1" in
    --local) LOCAL="${2:?--local pide una carpeta}"; shift ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
  shift
done
HOST="$(leer HOST_SSH)"
DEC="$KIT/entrada/estacion3/decision.json"
[ -f "$DEC" ] || { echo "✗ falta $DEC: cópiala de la estación 3 (~/dojo-b3/decision.json)"; exit 1; }
LEE='import json,sys; d=json.load(open(sys.argv[1])); print(d.get("esquema"), "|", d.get("pre"), "|", d.get("engine_sha256"), "|", "si" if d.get("muestra") else "no")'
IFS='|' read -r ESQ PRE ENG_SHA MUESTRA <<< "$(python3 -c "$LEE" "$DEC")"
ESQ="$(echo $ESQ)"; PRE="$(echo $PRE)"; ENG_SHA="$(echo $ENG_SHA)"; MUESTRA="$(echo $MUESTRA)"
[ "$ESQ" = "borde/camara v1" ] || { echo "✗ $DEC no es la decisión de la estación 3 (esquema «$ESQ»)"; exit 1; }
echo "== la decisión de la estación 3: --pre $PRE, engine ${ENG_SHA:0:16}…$([ "$MUESTRA" = si ] && echo ' · MUESTRA del kit: trae la tuya')"

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
M="$TMP/memoria"; mkdir -p "$M/capturas" "$M/registros"
cp "$KIT"/jetson/*.py "$KIT"/jetson/*.sh "$KIT/caso.env" "$M/"
cp "$DEC" "$M/decision.json"
echo "== lo que viaja: $(du -sh "$M" | cut -f1), $(find "$M" -type f | wc -l | tr -d ' ') archivos"

if [ -n "$LOCAL" ]; then
  mkdir -p "$LOCAL"
  COPYFILE_DISABLE=1 tar -C "$TMP" -cf - memoria | tar -C "$LOCAL" -xf -
  [ -f "$LOCAL/camara/camara.py" ] && echo "   la estación 3 está en $LOCAL/camara" || echo "   (sin $LOCAL/camara: la estación 3 no se revisa)"
  echo "✓ en $LOCAL/memoria (sin Jetson)"
else
  COPYFILE_DISABLE=1 tar -C "$TMP" -czf - memoria | ssh "$HOST" 'mkdir -p ~/dojo && tar -xzf - -C ~/dojo && ls ~/dojo/memoria'
  ALLA="$(ssh "$HOST" 'test -f ~/dojo/camara/camara.py || { echo SIN_B3; exit 0; }; E=$(python3 -c "import json,os; print(os.path.expanduser(json.load(open(os.path.expanduser(\"~/dojo/camara/decision.json\")))[\"engine\"]))"); sha256sum "$E" 2>/dev/null | cut -d" " -f1')"
  if [ "$ALLA" = SIN_B3 ]; then echo "✗ en $HOST no está ~/dojo/camara/camara.py: corre la estación 3 (su mac/llevar.sh) antes"; exit 1
  elif [ "$ALLA" = "$ENG_SHA" ]; then echo "✓ en $HOST:~/dojo/memoria/ · la estación 3 está en ~/dojo/camara/ con el mismo engine"
  elif [ -z "$ALLA" ]; then echo "✗ en $HOST no encuentro el engine de ~/dojo/camara/decision.json"; exit 1
  else echo "✗ el engine de $HOST (sha256 ${ALLA:0:16}…) no es el de la decisión de la estación 3 (${ENG_SHA:0:16}…): ¿la copiaste? ¿se reconstruyó?"; exit 1; fi
fi
