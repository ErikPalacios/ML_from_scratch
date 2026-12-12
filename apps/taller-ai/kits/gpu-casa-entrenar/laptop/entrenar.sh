#!/usr/bin/env bash
# Entrena la ResNet-50 del caso en la GPU de la laptop (estación 4 de «Tu GPU en casa»). Corre en Ubuntu (WSL2) de la laptop;
# se lanza desde tu Mac, un modo a la vez:
#   ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh escalera'   # ≈ 3 min: el batch máximo en FP32 y en FP16
#   ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh fp32'       # ≈ 5 min: 5 épocas en FP32, batch BATCH_FP32
#   ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh fp16'       # ≈ 4 min: 5 épocas en FP16 mixto, batch BATCH_FP16
#   ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh acum'       # ≈ 6 min: FP32, batch BATCH_ACUM × ACUMULAR
# (los tiempos son estimaciones del kit: la primera corrida real los confirma)
# Antes: la estación 2 (Docker Engine con el NVIDIA Container Toolkit) y, en esta laptop, el kit copiado desde la Mac y las
# fotos bajadas con datos/bajar.sh. No instala nada fuera de Docker: corre TU pipeline/entrenar.py dentro de la imagen de
# PyTorch, con la carpeta del kit montada en /kit.
# Deja, en ~/dojo/entrenar/:
#   escalera-cruda.txt                     (modo escalera)
#   entrenamiento-<modo>.txt               (fp32, fp16, acum: la captura de la corrida)
#   corridas/laptop-<modo>/                (pesos.pt, labels.json, metricas.json, captura.txt y el log completo)
set -euo pipefail

IMAGEN="pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime"   # la misma de la estación 3: PyTorch 2.15.0, CUDA 13.2, driver ≥ 580
KIT="$(cd "$(dirname "$0")/.." && pwd)"
MODO="${1:-}"
SMI_WIN="$(command -v nvidia-smi.exe || echo /mnt/c/Windows/System32/nvidia-smi.exe)"
CONSULTA="--query-gpu=name,memory.total,memory.used,driver_version --format=csv,noheader"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }

case "$MODO" in
  escalera|fp32|fp16|acum) ;;
  *) echo "uso: bash $0 escalera | fp32 | fp16 | acum"; exit 2 ;;
esac
[ -f "$KIT/caso.env" ] || { echo "no encuentro $KIT/caso.env: copia el kit desde la Mac (el paso «copiar» del README)"; exit 1; }
[ -f "$KIT/pipeline/entrenar.py" ] || { echo "no encuentro $KIT/pipeline/entrenar.py: copia el kit desde la Mac (con tu pipeline/)"; exit 1; }
command -v docker >/dev/null || { echo "no hay docker en WSL: es la estación 2 (wsl/instalar.sh)"; exit 1; }
COMMIT="$(leer DATASET_COMMIT)"
if [ "$MODO" != escalera ] && [ ! -f "$KIT/datos/GroceryStoreDataset-$COMMIT/.bajado-sha256" ]; then
  echo "faltan las fotos: bash $KIT/datos/bajar.sh (≈ 124 MB, una sola vez)"; exit 1
fi

echo "== la imagen de PyTorch (la primera vez baja ≈ 3.3 GB; si hiciste la estación 3, ya está)" >&2
docker image inspect "$IMAGEN" >/dev/null 2>&1 || docker pull "$IMAGEN" >&2

# Lo que dice Windows de su GPU justo antes: entrenar.py lo escribe en la sección «### windows» de la captura.
# $CONSULTA va sin comillas a propósito: son varios argumentos
# shellcheck disable=SC2086
SMI_WINDOWS="$("$SMI_WIN" $CONSULTA 2>&1 | tr -d '\r' || echo "[nvidia-smi.exe no respondió]")"
export SMI_WINDOWS

# --gpus all: la GPU dentro del contenedor (estación 2).
# --ipc=host: los workers del DataLoader le pasan los batches al proceso principal por memoria compartida (/dev/shm); Docker
#   le da 64 MB al contenedor y un batch de 96 fotos de 224 × 224 en float32 ya pesa ≈ 55 MiB, y con 4 workers hay varios en camino: sin esto, se cae a la mitad.
# --user: los archivos que escribe (pesos, capturas) quedan tuyos, no de root.
# HOME y TORCH_HOME en cache/: ahí bajan los pesos de ImageNet (97.8 MB) una vez, y se quedan para la corrida siguiente.
correr() {
  docker run --rm --gpus all --ipc=host --user "$(id -u):$(id -g)" \
    -e HOME=/kit/cache -e TORCH_HOME=/kit/cache/torch -e SMI_WINDOWS \
    -v "$KIT":/kit -w /kit "$IMAGEN" "$@"
}
mkdir -p "$KIT/cache" "$KIT/corridas"

if [ "$MODO" = escalera ]; then
  SALIDA="$KIT/escalera-cruda.txt"
  echo "== la escalera de batches en FP32 y en FP16 (≈ 3 min; termina cada una en su OOM, a propósito)" >&2
  correr python pipeline/entrenar.py escalera --dispositivo cuda --salida escalera-cruda.txt >/dev/null 2>"$KIT/corridas/escalera.log" \
    || { codigo=$?; { cat "$KIT/corridas/escalera.log"; echo "[código $codigo: entrenar.py escalera se detuvo]"; } > "$SALIDA"; }
  cat "$SALIDA"
  echo >&2
  echo "Listo: $SALIDA. En tu Mac: scp laptop-dojo:~/dojo/entrenar/escalera-cruda.txt entrada/" >&2
  exit 0
fi

BATCH_FP32="$(leer BATCH_FP32)"; BATCH_FP16="$(leer BATCH_FP16)"; BATCH_ACUM="$(leer BATCH_ACUM)"; ACUMULAR="$(leer ACUMULAR)"
case "$MODO" in
  fp32) ARGS=(--precision fp32 --batch "$BATCH_FP32") ;;
  fp16) ARGS=(--precision fp16 --batch "$BATCH_FP16") ;;
  acum) ARGS=(--precision fp32 --batch "$BATCH_ACUM" --acumular "$ACUMULAR") ;;
esac
CARPETA="corridas/laptop-$MODO"
SALIDA="$KIT/entrenamiento-$MODO.txt"
rm -rf "${KIT:?}/$CARPETA"
mkdir -p "$KIT/$CARPETA"
echo "== datos.py: el manifest de las 13 clases (≈ 1 s)" >&2
correr python pipeline/datos.py >/dev/null
echo "== entrenar.py ${ARGS[*]} (una línea por época, ≈ 1 min cada una)" >&2
# stderr (una línea por época) va a la pantalla y al log; stdout (la captura entera, al final) solo al log
if correr python pipeline/entrenar.py entrenar --dispositivo cuda "${ARGS[@]}" --salida "$CARPETA" > "$KIT/$CARPETA/salida.log" \
     2> >(tee "$KIT/$CARPETA/errores.log" >&2); then
  cp "$KIT/$CARPETA/captura.txt" "$SALIDA"
else
  codigo=$?
  { echo "# entrenamiento | entrenar.sh $MODO | $(date -Iseconds) | $(hostname) | se detuvo"
    echo; echo "### windows"; echo "$SMI_WINDOWS"; echo "### error"; tail -n 40 "$KIT/$CARPETA/errores.log"
    echo "[código $codigo: entrenar.py se detuvo; arriba, las últimas 40 líneas de su stderr]"; } > "$SALIDA"
fi
sleep 1   # que tee termine de escribir
cat "$SALIDA"
echo >&2
echo "Listo: $SALIDA. En tu Mac:" >&2
echo "  scp laptop-dojo:~/dojo/entrenar/entrenamiento-$MODO.txt entrada/" >&2
echo "  scp -r laptop-dojo:~/dojo/entrenar/$CARPETA corridas/" >&2
