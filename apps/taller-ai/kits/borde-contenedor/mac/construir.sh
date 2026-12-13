#!/usr/bin/env bash
# Construye la imagen de la banda en tu Mac con docker buildx, para la Jetson (linux/arm64), y deja lo que pasó en
# entrada/construir.txt. La primera vez ≈ 1–3 min (baja la base si no está y corre apt y pip); después, segundos (caché de capas).
#   bash mac/construir.sh                                   # el contexto de ~/dojo-b5/contexto (mac/contexto.sh)
#   bash mac/construir.sh --contexto DIR
#   bash mac/construir.sh --plataforma linux/amd64          # el contraste: para una PC (x86_64). → entrada/construir-amd64.txt
#   bash mac/construir.sh --sin-cache                       # desde cero (docker buildx build --no-cache): el tiempo de la primera vez
#   bash mac/construir.sh --salida construir-actualizacion   # la captura con otro nombre (entrada/<nombre>.txt)
# La imagen: $IMAGEN:<HUELLA> (caso.env; DOJO_IMAGEN la cambia), con --provenance=false --sbom=false (sin manifiestos de
# atestación: el Docker 20.10 de la Jetson no los entiende) y --load (queda en el Docker de tu Mac, lista para docker save).
# Una Mac con Apple Silicon es arm64 como la Jetson: buildx construye sin emular. En una Mac Intel emularía con QEMU (lento).
set -uo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
CTX="$HOME/dojo-b5/contexto"; PLAT="$(leer PLATAFORMA)"; SINCACHE=""; NOMBRE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --contexto) CTX="${2:?--contexto pide una carpeta}"; shift ;;
    --plataforma) PLAT="${2:?--plataforma pide linux/arm64 o linux/amd64}"; shift ;;
    --sin-cache) SINCACHE=--no-cache; shift; continue ;;
    --salida) NOMBRE="${2:?--salida pide un nombre}"; shift ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
  shift
done
[ -f "$CTX/HUELLA" ] || { echo "✗ no hay contexto en $CTX: bash mac/contexto.sh"; exit 1; }
IMG="${DOJO_IMAGEN:-$(leer IMAGEN)}"; HUELLA="$(cat "$CTX/HUELLA")"
ARCH="${PLAT#linux/}"; ETIQ="$IMG:$HUELLA"; SAL="$KIT/entrada/construir.txt"
[ "$PLAT" != "$(leer PLATAFORMA)" ] && { ETIQ="$IMG:$HUELLA-$ARCH"; SAL="$KIT/entrada/construir-$ARCH.txt"; }
[ -n "$NOMBRE" ] && SAL="$KIT/entrada/$NOMBRE.txt"
ONNX_SHA="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["onnx_sha256"])' "$CTX/contrato.json")"
BASE="$(leer BASE_IMAGEN)@$(leer BASE_DIGEST)"
CMD=(docker buildx build --platform "$PLAT" --provenance=false --sbom=false --load --progress=plain ${SINCACHE:+"$SINCACHE"}
     --build-arg "BASE=$BASE" --build-arg "HUELLA=$HUELLA" --build-arg "ONNX_SHA256=$ONNX_SHA" --build-arg "BASE_DIGEST=$(leer BASE_DIGEST)"
     -t "$ETIQ" -f "$CTX/Dockerfile" "$CTX")
mkdir -p "$KIT/entrada"
if [ -f "$SAL" ]; then mkdir -p "$KIT/entrada/anteriores"; mv "$SAL" "$KIT/entrada/anteriores/$(basename "$SAL" .txt)-$(date +%Y%m%d-%H%M%S).txt"; fi
ahora() { python3 -c 'import time; print("%.2f" % time.time())'; }
TMP="$(mktemp)"; trap 'rm -f "$TMP"' EXIT
T0="$(ahora)"; "${CMD[@]}" > "$TMP" 2>&1; RC=$?; T1="$(ahora)"
{
  echo "# construir | construir.sh v1 | $(date -Iseconds 2>/dev/null || date +%Y-%m-%dT%H:%M:%S%z) | host $(hostname -s)"
  echo
  echo "### mac"
  echo "uname_m $(uname -m)"
  echo "macos $(sw_vers -productVersion 2>/dev/null || uname -sr)"
  echo "docker_cliente $(docker version --format '{{.Client.Version}}' 2>/dev/null)"
  echo "docker_servidor $(docker version --format '{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}' 2>/dev/null)"
  echo "buildx $(docker buildx version 2>/dev/null | cut -d' ' -f2)"
  echo "constructor $(docker buildx inspect 2>/dev/null | grep -m1 -E '^Driver:' | tr -s ' ' | cut -d' ' -f2) · $(docker buildx inspect 2>/dev/null | grep -m1 -E '^Platforms:' | cut -d: -f2- | sed 's/^ *//')"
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
    docker image inspect "$ETIQ" --format 'id {{.Id}}{{"\n"}}arquitectura {{.Architecture}}{{"\n"}}os {{.Os}}{{"\n"}}bytes {{.Size}}'
  else
    echo "no se construyó"
  fi
  echo "### fin"
} > "$SAL"
grep -E "^#[0-9]+ (\[|DONE|CACHED|ERROR)|^ERROR|error:" "$SAL" | grep -v "^#[0-9]* \[internal\]" | cut -c1-160 | tail -25
echo "→ $SAL · código $RC · $(sed -n '/^### segundos/{n;p;}' "$SAL") s"
[ "$RC" = 0 ] && echo "✓ $ETIQ ($(docker image inspect "$ETIQ" --format '{{.Architecture}}'))"
exit "$RC"
