#!/usr/bin/env bash
# Construye la imagen de la estación 8 encima de la de la estación 7, para la Jetson (linux/arm64), y deja lo que pasó en
# entrada/construir.txt. Segundos: solo hay una capa nueva (el código, kilobytes).
#   bash mac/construir.sh                       # el contexto de ~/dojo-b8/contexto (mac/contexto.sh)
#   bash mac/construir.sh --contexto DIR
# La imagen: $IMAGEN:<HUELLA> (caso.env; DOJO_IMAGEN la cambia), --provenance=false --sbom=false (el Docker 20.10 de la Jetson no
# entiende los manifiestos de atestación) y --load. «### capas» compara sus capas con las de la imagen de abajo: las que son
# nuevas son lo único que viaja a la Jetson con un registro.
set -uo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
CTX="${DOJO_B8:-$HOME/dojo-b8}/contexto"
while [ $# -gt 0 ]; do
  case "$1" in
    --contexto) CTX="${2:?--contexto pide una carpeta}"; shift ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
  shift
done
[ -f "$CTX/HUELLA" ] || { echo "✗ no hay contexto en $CTX: bash mac/contexto.sh"; exit 1; }
IMG="${DOJO_IMAGEN:-$(leer IMAGEN)}"; HUELLA="$(cat "$CTX/HUELLA")"; BASE="$(cat "$CTX/BASE_B7")"
ETIQ="$IMG:$HUELLA"; SAL="$KIT/entrada/construir.txt"
docker image inspect "$BASE" > /dev/null 2>&1 || { echo "✗ no está $BASE en el Docker de tu Mac: constrúyela con la estación 7 (mac/contexto.sh + mac/construir.sh)"; exit 1; }
CMD=(docker buildx build --platform "$(leer PLATAFORMA)" --provenance=false --sbom=false --load --progress=plain
     --build-arg "BASE_B7=$BASE" --build-arg "HUELLA=$HUELLA" -t "$ETIQ" -f "$CTX/Dockerfile" "$CTX")
mkdir -p "$KIT/entrada"
if [ -f "$SAL" ]; then mkdir -p "$KIT/entrada/anteriores"; mv "$SAL" "$KIT/entrada/anteriores/construir-$(date +%Y%m%d-%H%M%S).txt"; fi
ahora() { python3 -c 'import time; print("%.2f" % time.time())'; }
TMP="$(mktemp)"; trap 'rm -f "$TMP"' EXIT
T0="$(ahora)"; "${CMD[@]}" > "$TMP" 2>&1; RC=$?; T1="$(ahora)"
{
  echo "# construir | construir.sh v1 (estación 8) | $(date +%Y-%m-%dT%H:%M:%S%z) | host $(hostname -s)"
  echo
  echo "### mac"
  echo "uname_m $(uname -m)"
  echo "docker_servidor $(docker version --format '{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}' 2>/dev/null)"
  echo "### comando"
  echo "${CMD[*]}"
  echo "### buildx"
  cat "$TMP"
  echo "### codigo"
  echo "$RC"
  echo "### segundos"
  python3 -c "print('%.2f' % ($T1 - $T0))"
  echo "### imagen"
  if [ "$RC" = 0 ]; then
    echo "etiqueta $ETIQ"
    echo "base $BASE"
    docker image inspect "$ETIQ" --format 'id {{.Id}}{{"\n"}}arquitectura {{.Architecture}}{{"\n"}}bytes {{.Size}}'
    echo "bytes_base $(docker image inspect "$BASE" --format '{{.Size}}')"
    echo "### capas"
    python3 - "$(docker image inspect "$BASE" --format '{{json .RootFS.Layers}}')" "$(docker image inspect "$ETIQ" --format '{{json .RootFS.Layers}}')" <<'PY'
import json, sys
abajo, nueva = json.loads(sys.argv[1]), json.loads(sys.argv[2])
print("capas_base {}".format(len(abajo)))
print("capas_imagen {}".format(len(nueva)))
print("capas_compartidas {}".format(sum(1 for c in nueva if c in abajo)))
print("capas_nuevas {}".format(sum(1 for c in nueva if c not in abajo)))
for c in nueva:
    if c not in abajo:
        print("capa_nueva {}".format(c))
PY
    echo "### historia"
    docker history --format '{{.Size}}\t{{.CreatedBy}}' "$ETIQ" | head -6 | cut -c1-150
  else
    echo "no se construyó"
  fi
  echo "### fin"
} > "$SAL"
grep -E "^#[0-9]+ (\[|DONE|CACHED|ERROR)|^ERROR|error:" "$SAL" | grep -v "^#[0-9]* \[internal\]" | cut -c1-160 | tail -12
echo "→ $SAL · código $RC · $(sed -n '/^### segundos/{n;p;}' "$SAL") s"
[ "$RC" = 0 ] && { echo "✓ $ETIQ · $(grep -c '^capa_nueva' "$SAL") capa(s) nueva(s) encima de $BASE"; mkdir -p "${DOJO_B8:-$HOME/dojo-b8}"; echo "$ETIQ" > "${DOJO_B8:-$HOME/dojo-b8}/imagen.txt"; }
exit "$RC"
