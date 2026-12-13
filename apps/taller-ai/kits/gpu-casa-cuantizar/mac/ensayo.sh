#!/usr/bin/env bash
# El ensayo en tu Mac (estación 5 de «Tu GPU en casa»): el MISMO GGUF que corre la laptop (Qwen3-4B Q4_K_M), servido con
# llama-server de Homebrew en la GPU de tu Mac (Metal), medido con TU pipeline/cliente.py. Prueba el cliente de punta a punta
# antes de ir a la laptop, y te deja una cifra real de tu Mac para la tabla.
#   bash mac/ensayo.sh            # ≈ 3 min: velocidad y examen → corridas/mac-q4/ (velocidad.json, examen.json, captura.txt)
#   bash mac/ensayo.sh bench      # opcional, ≈ 2 min: llama-bench con Llama 2 7B Q4_0 en tu Mac → corridas/mac-bench.txt
# Antes: brew install llama.cpp (1.1.0 o más nuevo) y bash laptop/bajar.sh q4 (y llama2 para el bench).
set -uo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KIT" || exit 1
leer() { grep -m1 "^$1=" caso.env | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
PUERTO=8501
command -v llama-server >/dev/null || { echo "✗ no hay llama-server: brew install llama.cpp"; exit 1; }
mkdir -p corridas

if [ "${1:-}" = bench ]; then
  M="modelos/$(leer GGUF_LLAMA2)"
  [ -f "$M" ] || { echo "✗ falta $M: bash laptop/bajar.sh llama2 (≈ 3.8 GB)"; exit 1; }
  { echo "# bench | bench.sh v1 | mac | $(date -Iseconds) | tu-mac"; echo
    echo "### dispositivo"; sysctl -n machdep.cpu.brand_string
    # igual que la tabla pública (discusión 15013 de llama.cpp): todas las capas en la GPU, sin y con flash attention
    echo "### tabla"; llama-bench -m "$M" -ngl 99 -fa 0,1 2>&1 | grep -E '^\||^build'
    echo "### fin"; } > corridas/mac-bench.txt
  cat corridas/mac-bench.txt
  exit 0
fi

M="modelos/$(leer GGUF_Q4)"
[ -f "$M" ] || { echo "✗ falta $M: bash laptop/bajar.sh q4 (≈ 2.5 GB)"; exit 1; }
if curl -sf --max-time 2 "http://127.0.0.1:$PUERTO/health" >/dev/null; then echo "✗ ya hay algo en el puerto $PUERTO"; exit 1; fi
SALIDA=corridas/mac-q4
rm -rf "$SALIDA"; mkdir -p "$SALIDA"
LOG="$SALIDA/llama-server.log"
echo "== llama-server en tu Mac: $M, contexto $(leer CONTEXTO), una conversación, sin razonamiento"
llama-server -m "$M" --alias mac-q4 --host 127.0.0.1 --port $PUERTO -c "$(leer CONTEXTO)" -np 1 -ngl 99 -fa on --reasoning off -lv 4 > "$LOG" 2>&1 &
SERVIDOR=$!
trap 'kill $SERVIDOR 2>/dev/null' EXIT
for _ in $(seq 1 120); do curl -sf --max-time 2 "http://127.0.0.1:$PUERTO/health" >/dev/null && break; sleep 0.5; done
python3 pipeline/cliente.py todo --config mac-q4 --url "http://127.0.0.1:$PUERTO/v1" --salida "$SALIDA"
CODIGO=$?
kill $SERVIDOR 2>/dev/null; wait $SERVIDOR 2>/dev/null; trap - EXIT
{ echo "# captura | motor.sh v1 | mac-q4 | $(date -Iseconds) | tu-mac"; echo
  echo "### config"; echo "config=mac-q4 imagen=llama-server-$(llama-server --version 2>&1 | grep -m1 '^version' | cut -d' ' -f2) util=-"
  echo "### arranque"; echo "estado=listo segundos=0"
  echo "### log"; grep -E 'build [0-9]|model buffer size|KV buffer size|compute buffer size|offloaded|flash_attn|llama_context: n_ctx  ' "$LOG" | cut -c1-400
  echo "### fin"; } > "$SALIDA/captura.txt"
exit $CODIGO
