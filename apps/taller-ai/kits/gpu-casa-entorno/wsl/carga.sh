#!/usr/bin/env bash
# La primera lectura de calor: N minutos de carga en la GPU con nvidia-smi anotando cada S segundos, de los dos lados
# (Windows: nvidia-smi.exe; WSL: nvidia-smi). Deja ~/dojo/calor-crudo.txt, que lee pipeline/calor.py en tu Mac.
#
#   desde tu Mac:  ssh laptop-dojo 'bash ~/dojo/wsl/carga.sh 5 5'      (≈ 7 min: 30 s de reposo, 5 de carga, 1 de enfriar)
#
# La carga es nbody, un programa de ejemplo de NVIDIA (CUDA samples) que simula gravedad entre cuerpos: puro cálculo en la
# GPU, y al final de cada corrida dice cuántos GFLOP/s hizo. Corre en el contenedor de la documentación de Docker para GPUs
# (nvcr.io/nvidia/k8s/cuda-sample:nbody, CUDA 11.7.1: un driver 580 o más nuevo lo corre). Cada corrida dura ≈ 30 s [por medir]; se
# repite hasta cumplir los minutos. Si los GFLOP/s caen mientras la temperatura sube, la GPU está frenando (throttling).
# Con la laptop conectada a la corriente, sobre una mesa (no en la cama) y sin nada tapando las rejillas.
set -uo pipefail
MIN="${1:-5}"
S="${2:-5}"
SALIDA="${3:-$HOME/dojo/calor-crudo.txt}"
IMAGEN="nvcr.io/nvidia/k8s/cuda-sample:nbody"
CUERPOS=262144     # más cuerpos, corridas más largas: con 262,144 y 50 iteraciones, ≈ 30 s en una RTX 2060 [por medir]
ITER=50
CAMPOS="timestamp,temperature.gpu,power.draw,clocks.sm,clocks.max.sm,utilization.gpu,pstate"
FRENOS="clocks_event_reasons.hw_thermal_slowdown,clocks_event_reasons.sw_thermal_slowdown,clocks_event_reasons.sw_power_cap"
mkdir -p "$(dirname "$SALIDA")"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT

SMI_WIN="$(command -v nvidia-smi.exe || echo /mnt/c/Windows/System32/nvidia-smi.exe)"
SMI_WSL="$(command -v nvidia-smi || echo /usr/lib/wsl/lib/nvidia-smi)"
win() { (cd /mnt/c && "$SMI_WIN" "$@" 2>&1) | tr -d '\r'; }

# Los nombres de los motivos de freno cambiaron en el driver 530 (clocks_throttle_reasons → clocks_event_reasons) y el 535
# volvió a aceptar los viejos. Se pregunta al nvidia-smi de Windows cuáles conoce, en vez de suponerlo.
if ! win --help-query-gpu | grep -q 'clocks_event_reasons.hw_thermal_slowdown'; then
  FRENOS="${FRENOS//clocks_event_reasons/clocks_throttle_reasons}"
fi
Q="$CAMPOS,$FRENOS"

echo "Bajando la imagen de la carga (≈ 122 MB, solo la primera vez)…"
docker pull -q "$IMAGEN" > /dev/null || { echo "✗ no pude bajar $IMAGEN"; exit 1; }

anotar() {   # $1: hasta cuándo (segundos de $SECONDS)
  while [ "$SECONDS" -lt "$1" ]; do
    win --query-gpu="$Q" --format=csv,noheader >> "$T/win.csv"
    "$SMI_WSL" --query-gpu="$Q" --format=csv,noheader >> "$T/wsl.csv" 2>&1
    sleep "$S"
  done
}

win --query-gpu="$Q" --format=csv | head -1 > "$T/win.csv"
"$SMI_WSL" --query-gpu="$Q" --format=csv 2>&1 | head -1 > "$T/wsl.csv"
echo "reposo $(date -Iseconds)" > "$T/fases"
echo "30 s de reposo…"
anotar $((SECONDS + 30))

echo "carga $(date -Iseconds)" >> "$T/fases"
echo "$MIN min de carga (nbody, $CUERPOS cuerpos × $ITER iteraciones por corrida)…"
fin=$((SECONDS + MIN * 60))
anotar "$fin" &
n=0
while [ "$SECONDS" -lt "$fin" ]; do
  n=$((n + 1))
  echo "=== corrida $n · $(date -Iseconds)" >> "$T/nbody.txt"
  docker run --rm --gpus all "$IMAGEN" nbody -gpu -benchmark -numbodies="$CUERPOS" -i="$ITER" 2>&1 \
    | grep -E 'bodies|GFLOP|interactions|Error|error' >> "$T/nbody.txt"
  printf '.'
done
wait
echo
echo "fin-carga $(date -Iseconds)" >> "$T/fases"
echo "60 s de enfriar…"
anotar $((SECONDS + 60))
echo "fin $(date -Iseconds)" >> "$T/fases"

{
  echo "# calor-crudo | carga.sh v1 | $(date -Iseconds) | $(hostname) | $MIN min cada $S s"
  echo
  echo "### fases"; cat "$T/fases"; echo
  echo "### windows"; cat "$T/win.csv"; echo
  echo "### wsl"; cat "$T/wsl.csv"; echo
  echo "### nbody"; cat "$T/nbody.txt"; echo
  echo "### fin"
} > "$SALIDA"
echo "Listo: $SALIDA ($n corridas de nbody). En tu Mac: scp laptop-dojo:~/dojo/calor-crudo.txt entrada/"
