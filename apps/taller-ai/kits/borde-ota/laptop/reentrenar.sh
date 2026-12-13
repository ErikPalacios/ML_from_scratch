#!/usr/bin/env bash
# Reentrena con lo del campo en la GPU de la laptop (WSL2 + Docker con GPU, estación 2), con la imagen de PyTorch de la
# estación 4 y el kit de la estación 4 TAL CUAL (~/dojo/entrenar: su pipeline/, sus fotos y sus pesos de corridas/laptop-fp16/).
# Se lanza desde tu Mac (mac/reentrenar-laptop.sh lleva el campo y lo llama):
#   ssh laptop-dojo 'bash ~/dojo/ota/laptop/reentrenar.sh'          # ≈ 3–6 min [estimación del kit: la corrida real lo dice]
# Lee ~/dojo/ota/campo/ (manifest-campo.csv y fotos/) y deja ~/dojo/ota/reentreno/: model.onnx, labels.json, preprocesado.json,
# paridad.json, export.json, pesos.pt, reentreno.json y reentreno.txt (la captura: «# reentreno | reentrenar.py v1»).
# No escribe nada en ~/dojo/entrenar/ (el modelo de la estación 4 se queda como estaba: es el padre).
set -euo pipefail
AQUI="$(cd "$(dirname "$0")/.." && pwd)"                # ~/dojo/ota
A4="${DOJO_A4:-$HOME/dojo/entrenar}"
IMAGEN="${DOJO_IMAGEN_PYTORCH:-pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime}"   # la de la estación 4
CAMPO="$AQUI/campo"; SAL="$AQUI/reentreno"
[ -f "$A4/pipeline/entrenar.py" ] && [ -f "$A4/pipeline/exportar.py" ] || { echo "✗ no está el kit de la estación 4 en $A4 (DOJO_A4)"; exit 1; }
[ -f "$A4/corridas/laptop-fp16/pesos.pt" ] || { echo "✗ faltan $A4/corridas/laptop-fp16/pesos.pt: la estación 4 (entrenar.sh fp16)"; exit 1; }
[ -f "$CAMPO/manifest-campo.csv" ] || { echo "✗ falta $CAMPO/manifest-campo.csv: en tu Mac, bash mac/reentrenar-laptop.sh (lo trae)"; exit 1; }
command -v docker > /dev/null || { echo "✗ no hay docker en WSL: es la estación 2"; exit 1; }
docker image inspect "$IMAGEN" > /dev/null 2>&1 || { echo "✗ no está $IMAGEN: es la de la estación 4 (docker pull, ≈ 3.3 GB)"; exit 1; }
mkdir -p "$SAL" "$A4/cache"
# Los montajes: la estación 4 en /a4 (solo lectura: aquí no se toca), esta estación en /ota (reentrenar.py, caso.env, campo y
# la salida). --ipc=host y --user como en la estación 4.
docker run --rm --gpus all --ipc=host --user "$(id -u):$(id -g)" \
  -e HOME=/a4cache -e TORCH_HOME=/a4cache/torch \
  -v "$A4":/a4:ro -v "$A4/cache":/a4cache -v "$AQUI":/ota -w /ota "$IMAGEN" \
  python laptop/reentrenar.py --a4 /a4 --campo /ota/campo --salida /ota/reentreno --dispositivo cuda --precision fp16 \
  2>&1 | tee "$SAL/log.txt"
[ -f "$SAL/reentreno.txt" ] && echo "→ $SAL/reentreno.txt" || { echo "✗ no terminó: mira $SAL/log.txt"; exit 1; }
