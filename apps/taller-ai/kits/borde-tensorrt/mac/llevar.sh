#!/usr/bin/env bash
# Lleva a la Jetson lo que necesita la estación: el modelo de la estación 4 (el ONNX y su contrato), las fotos de prueba de
# las 13 clases con su índice, y los scripts de jetson/ con caso.env. Corre en tu Mac (bash 3.2). ≈ 1 min por la red de casa
# (≈ 94 MB del ONNX, ≈ 37 MB de fotos y ≈ 19 MB de tensores: ≈ 150 MB; medido el tamaño, no el tiempo).
#   bash mac/llevar.sh ~/dojo-a4                    # a jetson-dojo:~/dojo/ (HOST_SSH de caso.env)
#   bash mac/llevar.sh ~/dojo-a4 --sin-fotos        # solo el modelo y los scripts (las fotos ya están allá)
#   bash mac/llevar.sh ~/dojo-a4 --local /tmp/dojo  # sin Jetson: arma la carpeta ~/dojo de la Jetson en tu Mac, para ver qué viaja
# Antes de mandar nada revisa: que el ONNX diga opset ≤ OPSET_MAX (jetson/onnx_info.py), que sea el mismo de export.json (su
# sha256), y que el preprocesado de la estación 4 y la copia de jetson/ sean el mismo archivo (PREPROCESS_SHA256).
# Con el venv de la estación 4 (VENV_A4, por omisión <A4>/.venv) arma mac/tensores.py: los 32 tensores que vio PyTorch en la
# paridad, para que la Jetson pruebe solo su engine (su Pillow decodifica el JPEG distinto: ver mac/tensores.py).
# Deja una copia del contrato (labels, paridad, export, preprocesado e índice) en entrada/contrato/: la Mac la usa para
# calificar lo que haga la Jetson. La anterior se mueve a entrada/anteriores/.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
sha256() { if command -v sha256sum >/dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
A4="${1:-}"; shift || true
[ -n "$A4" ] && [ -d "$A4" ] || { echo "uso: bash mac/llevar.sh <carpeta de la estación 4> [--sin-fotos] [--local DIR]"; exit 2; }
A4="$(cd "$A4" && pwd)"
FOTOS=1; LOCAL=""
while [ $# -gt 0 ]; do
  case "$1" in
    --sin-fotos) FOTOS=0 ;;
    --local) LOCAL="${2:?--local pide una carpeta}"; shift ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
  shift
done
HOST="$(leer HOST_SSH)"; OPSET_MAX="$(leer OPSET_MAX)"; PRE_SHA="$(leer PREPROCESS_SHA256)"
M="$A4/modelo"
for f in model.onnx labels.json preprocesado.json paridad.json export.json; do
  [ -f "$M/$f" ] || { echo "✗ falta $M/$f: corre la estación 4 (pipeline/exportar.py) o el plan B (mac/resnet50-imagenet.py)"; exit 1; }
done

echo "== el modelo: $M/model.onnx"
python3 "$KIT/jetson/onnx_info.py" --max "$OPSET_MAX" "$M/model.onnx" | sed 's/^/   /' || { echo "✗ este ONNX no lo entiende TensorRT 8.2: no se manda"; exit 1; }
DICE="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["onnx_sha256"])' "$M/export.json")"
[ "$DICE" = "$(sha256 "$M/model.onnx")" ] || { echo "✗ export.json habla de otro ONNX (onnx_sha256 $DICE): exporta otra vez, juntos"; exit 1; }
echo "   export.json: es el mismo ONNX (sha256 ${DICE:0:16}…)"

echo "== el preprocesado"
for p in "$A4/mundo/preprocess.py" "$KIT/jetson/preprocess.py"; do
  [ "$(sha256 "$p")" = "$PRE_SHA" ] || { echo "✗ $p no es el preprocesado de la estación 4 (sha256 $(sha256 "$p")): la Jetson vería las fotos distinto"; exit 1; }
done
echo "   el de la estación 4 y el de jetson/ son el mismo archivo (sha256 ${PRE_SHA:0:16}…)"

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
D="$TMP/dojo"; mkdir -p "$D/tensorrt" "$D/modelo" "$D/fotos"
cp "$KIT"/jetson/*.py "$KIT"/jetson/*.sh "$KIT/caso.env" "$D/tensorrt/"
cp "$M"/model.onnx "$M"/labels.json "$M"/preprocesado.json "$M"/paridad.json "$M"/export.json "$D/modelo/"

echo "== los tensores de la paridad (con el venv de la estación 4)"
VENV_A4="${VENV_A4:-$A4/.venv}"
[ -x "$VENV_A4/bin/python" ] || { echo "✗ no encuentro $VENV_A4/bin/python: el venv de la estación 4 (o VENV_A4=/ruta/al/venv)"; exit 1; }
"$VENV_A4/bin/python" "$KIT/mac/tensores.py" "$A4" "$D/modelo" || exit 1

MAN="$A4/datos/manifest.csv"
[ -f "$MAN" ] || { echo "✗ falta $MAN: en la estación 4, python pipeline/datos.py"; exit 1; }
awk -F, 'NR == 1 {print "ruta,label,clase"} NR > 1 && $1 == "test" {print $2 "," $4 "," $3}' "$MAN" > "$D/fotos/indice.csv"
N="$(($(wc -l < "$D/fotos/indice.csv") - 1))"
if [ "$FOTOS" = 1 ]; then
  GSD=""
  for d in "$A4"/datos/GroceryStoreDataset-*/dataset; do [ -d "$d" ] && GSD="$d" && break; done
  [ -n "$GSD" ] || { echo "✗ no están las fotos en $A4/datos/: bash datos/bajar.sh en la estación 4"; exit 1; }
  (cd "$GSD" && tail -n +2 "$D/fotos/indice.csv" | cut -d, -f1 | tar -cf - -T -) | (cd "$D/fotos" && tar -xf -)
  echo "== las fotos: $N de test (13 clases), $(du -sh "$D/fotos" | cut -f1)"
else
  echo "== las fotos: no se mandan (--sin-fotos); el índice sí ($N)"
fi

mkdir -p "$KIT/entrada"
if [ -d "$KIT/entrada/contrato" ]; then
  mkdir -p "$KIT/entrada/anteriores"
  mv "$KIT/entrada/contrato" "$KIT/entrada/anteriores/contrato-$(date +%Y%m%d-%H%M%S)"
fi
mkdir -p "$KIT/entrada/contrato"
cp "$M"/labels.json "$M"/preprocesado.json "$M"/paridad.json "$M"/export.json "$D/fotos/indice.csv" "$D/modelo/tensores-paridad.json" "$KIT/entrada/contrato/"
echo "== entrada/contrato/: labels, preprocesado, paridad, export, índice y tensores-paridad.json (la anterior, en entrada/anteriores/)"

echo "== lo que viaja: $(du -sh "$D" | cut -f1)"
if [ -n "$LOCAL" ]; then
  mkdir -p "$LOCAL"
  COPYFILE_DISABLE=1 tar -C "$D" -cf - . | tar -C "$LOCAL" -xf -
  echo "✓ en $LOCAL (sin Jetson): $(find "$LOCAL" -type f | wc -l | tr -d ' ') archivos"
else
  COPYFILE_DISABLE=1 tar -C "$D" -czf - . | ssh "$HOST" 'mkdir -p ~/dojo && tar -xzf - -C ~/dojo && ls ~/dojo ~/dojo/modelo && echo "fotos: $(find ~/dojo/fotos -name "*.jpg" | wc -l)"'
  echo "✓ en $HOST:~/dojo/ (tensorrt/, modelo/, fotos/)"
fi
