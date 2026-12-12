#!/usr/bin/env bash
# Mide la memoria de la GPU con la ResNet-50 (estación 3 de «Tu GPU en casa»). Corre en Ubuntu (WSL2) de la laptop; se lanza
# desde tu Mac:   ssh laptop-dojo 'bash ~/dojo/vram/laptop/medir.sh'
# Antes: la estación 2 (Docker Engine con el NVIDIA Container Toolkit, y nvidia-smi respondiendo en un contenedor).
# Deja ~/dojo/vram/medicion-cruda.txt, que lee pipeline/comparar.py en tu Mac. No instala nada fuera de Docker: baja la
# imagen de PyTorch la primera vez (≈ 3.3 GB comprimida) y corre laptop/medir.py dentro, con esta carpeta montada en /kit.
set -euo pipefail

IMAGEN="pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime"   # PyTorch 2.15.0 + torchvision, CUDA 13.2: pide el driver 580 o más
KIT="$(cd "$(dirname "$0")/.." && pwd)"
SALIDA="$KIT/medicion-cruda.txt"
SMI_WIN="$(command -v nvidia-smi.exe || echo /mnt/c/Windows/System32/nvidia-smi.exe)"
CONSULTA="--query-gpu=name,memory.total,memory.used,driver_version --format=csv,noheader"

[ -f "$KIT/caso.env" ] || { echo "no encuentro $KIT/caso.env: copia el kit completo (scp -r laptop caso.env laptop-dojo:~/dojo/vram/)"; exit 1; }
command -v docker >/dev/null || { echo "no hay docker en WSL: es la estación 2 (wsl/instalar.sh)"; exit 1; }

echo "== la imagen de PyTorch (la primera vez baja ≈ 3.3 GB; después ya está)" >&2
docker image inspect "$IMAGEN" >/dev/null 2>&1 || docker pull "$IMAGEN" >&2

{
  echo "# medicion-cruda | medir.sh v1 | $(date -Iseconds) | $(hostname)"
  echo
  echo "### windows"
  # $CONSULTA va sin comillas a propósito: son varios argumentos
  # shellcheck disable=SC2086
  "$SMI_WIN" $CONSULTA 2>&1 | tr -d '\r' || echo "[nvidia-smi.exe no respondió]"
  echo "### wsl"
  # shellcheck disable=SC2086
  nvidia-smi $CONSULTA 2>&1 || echo "[nvidia-smi no respondió]"
} > "$SALIDA"

echo "== medir.py en el contenedor (≈ 1 a 3 min)" >&2
docker run --rm --gpus all -v "$KIT":/kit:ro -w /kit "$IMAGEN" python laptop/medir.py --caso /kit/caso.env >> "$SALIDA" 2>&1 \
  || echo "[código $?: medir.py se detuvo; lo de arriba es lo que alcanzó a escribir]" >> "$SALIDA"

{
  echo "### windows-despues"
  # shellcheck disable=SC2086
  "$SMI_WIN" $CONSULTA 2>&1 | tr -d '\r' || echo "[nvidia-smi.exe no respondió]"
  echo "### fin"
} >> "$SALIDA"

cat "$SALIDA"
echo >&2
echo "Listo: $SALIDA. En tu Mac: scp laptop-dojo:~/dojo/vram/medicion-cruda.txt entrada/" >&2
