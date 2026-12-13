#!/usr/bin/env bash
# La corrida de comparación (estación 5 de «Tu GPU en casa»): llama-bench con Llama 2 7B en Q4_0, el MISMO archivo y el MISMO
# comando de la tabla pública de llama.cpp (github.com/ggml-org/llama.cpp/discussions/15013). Así tu RTX 2060 queda en la
# misma regla que la RTX 2060 SUPER, la T4 o la GTX 1660 de esa tabla. Corre en Ubuntu (WSL2) de la laptop:
#   bash ~/dojo/cuantizar/laptop/bajar.sh llama2      # una vez: 3.8 GB, revisa tamaño y sha256
#   bash ~/dojo/cuantizar/laptop/bench.sh             # ≈ 2–6 min (la primera vez, + la compilación del PTX de Turing)
# Deja ~/dojo/cuantizar/capturas/bench.txt. Con el motor apagado: llama-bench necesita la GPU para él solo.
set -euo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
SMI_WIN="$(command -v nvidia-smi.exe || echo /mnt/c/Windows/System32/nvidia-smi.exe)"
CONSULTA="--query-gpu=name,memory.total,memory.used,driver_version --format=csv,noheader"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
# shellcheck disable=SC2086
windows() { "$SMI_WIN" $CONSULTA 2>&1 | tr -d '\r' || echo "[nvidia-smi.exe no respondió]"; }

IMAGEN="$(leer LLAMA_BENCH_IMAGEN)"
MODELO="$(leer GGUF_LLAMA2)"
[ -f "$KIT/modelos/$MODELO" ] || { echo "falta modelos/$MODELO: bash $KIT/laptop/bajar.sh llama2 (≈ 3.8 GB, una vez)"; exit 1; }
if docker ps --format '{{.Names}}' | grep -qx dojo-motor; then
  echo "el motor sigue arriba (dojo-motor): bash $KIT/laptop/motor.sh parar, y vuelve a correr esto"; exit 1
fi
mkdir -p "$KIT/capturas" "$KIT/cache/nv"
echo "== la imagen $IMAGEN (la primera vez baja ≈ 3.5 GB)" >&2
docker image inspect "$IMAGEN" >/dev/null 2>&1 || docker pull "$IMAGEN" >&2

# La imagen «full» de llama.cpp arranca en tools.sh: --bench (o -b) le pasa lo demás a llama-bench.
# -ngl 99: todas las capas en la GPU. -fa 0,1: una vuelta sin flash attention y otra con ella. Sin -p ni -n: las pruebas de
# omisión, pp512 (leer 512 tokens de golpe) y tg128 (escribir 128 tokens uno por uno), 5 repeticiones cada una.
# shellcheck disable=SC2054  # «0,1» es UN argumento de llama-bench (sin y con flash attention), no dos elementos
RUN=(docker run --rm --gpus all -v "$KIT/modelos":/modelos:ro
     -e CUDA_CACHE_PATH=/cache/nv -e CUDA_CACHE_MAXSIZE=4294967296 -v "$KIT/cache/nv":/cache/nv
     "$IMAGEN" --bench -m "/modelos/$MODELO" -ngl 99 -fa 0,1)
CAP="$KIT/capturas/bench.txt"
{ echo "# bench | bench.sh v1 | $(date -Iseconds) | $(hostname)"
  echo
  echo "### comando"; printf '%q ' "${RUN[@]}"; echo
  echo "### windows-antes"; windows; } > "$CAP"
T0=$(date +%s)
SALIDA="$("${RUN[@]}" 2>&1)" || { { echo "### error"; echo "$SALIDA" | tail -n 25; echo "### fin"; } >> "$CAP"; cat "$CAP"; exit 3; }
{ echo "### dispositivo"; echo "$SALIDA" | grep -E 'Device [0-9]|compute capability' | head -n 3
  echo "### tabla"; echo "$SALIDA" | grep -E '^\||^build'
  echo "### duracion"; echo "segundos=$(( $(date +%s) - T0 ))"
  echo "### fin"; } >> "$CAP"
cat "$CAP"
echo >&2
echo "Listo: $CAP. En tu Mac: scp laptop-dojo:~/dojo/cuantizar/capturas/bench.txt entrada/bench.txt" >&2
