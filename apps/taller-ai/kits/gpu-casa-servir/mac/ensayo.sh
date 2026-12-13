#!/usr/bin/env bash
# El ensayo en tu Mac (estación 6 de «Tu GPU en casa»): el MISMO GGUF que corre la laptop (Qwen3-4B Q4_K_M), servido con
# llama-server de Homebrew en la GPU de tu Mac (Metal) con 4 slots de 2,048 tokens, y cargado con TU pipeline/carga.py
# (la escalera de 1, 2 y 4 personas). Prueba el generador de carga de punta a punta antes de ir a la laptop, y deja una
# cifra real de tu Mac para el informe.
#   bash mac/ensayo.sh            # ≈ 2 min → corridas/mac-llama-4/ (carga.json, captura.txt, llama-server.log)
# Antes: brew install llama.cpp (1.1.0 o más nuevo) y bash laptop/bajar.sh q4 (≈ 2.5 GB; o cópialo de la estación 5).
set -uo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KIT" || exit 1
leer() { grep -m1 "^$1=" caso.env | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
PUERTO=8601
SLOTS=4
CTX="$(leer CTX_SLOT_APUESTA)"
command -v llama-server >/dev/null || { echo "✗ no hay llama-server: brew install llama.cpp"; exit 1; }
M="modelos/$(leer GGUF_Q4)"
[ -f "$M" ] || { echo "✗ falta $M: bash laptop/bajar.sh q4 (≈ 2.5 GB)"; exit 1; }
if curl -sf --max-time 2 "http://127.0.0.1:$PUERTO/health" >/dev/null; then echo "✗ ya hay algo en el puerto $PUERTO"; exit 1; fi
SALIDA=corridas/mac-llama-4
rm -rf "$SALIDA"; mkdir -p "$SALIDA"
LOG="$SALIDA/llama-server.log"
echo "== llama-server en tu Mac: $M, $SLOTS slots de $CTX tokens (-c $(( SLOTS * CTX ))), sin razonamiento, con /metrics"
llama-server -m "$M" --alias mac-llama-4 --host 127.0.0.1 --port $PUERTO -np $SLOTS -c $(( SLOTS * CTX )) -ngl 99 -fa on \
  --reasoning off --metrics -lv 4 > "$LOG" 2>&1 &
SERVIDOR=$!
trap 'kill $SERVIDOR 2>/dev/null' EXIT
for _ in $(seq 1 120); do curl -sf --max-time 2 "http://127.0.0.1:$PUERTO/health" >/dev/null && break; sleep 0.5; done
CARGA_ANTES="$(uptime)"
python3 pipeline/carga.py --config mac-llama-4 --url "http://127.0.0.1:$PUERTO/v1" --personas 1,2,4 --salida "$SALIDA"
CODIGO=$?
kill $SERVIDOR 2>/dev/null; wait $SERVIDOR 2>/dev/null; trap - EXIT
{ echo "# captura | motor.sh v2 | mac-llama-4 | $(date -Iseconds) | tu-mac"; echo
  echo "### config"; echo "config=mac-llama-4 imagen=llama-server-$(llama-server --version 2>&1 | grep -m1 '^version' | cut -d' ' -f2) util=- a_la_vez=$SLOTS contexto=$CTX"
  echo "### arranque"; echo "estado=listo segundos=0"
  # qué tan ocupada estaba tu Mac: con otros programas usando la CPU o la GPU, el ensayo sale más lento
  echo "### mac-ocupada"; echo "antes: $CARGA_ANTES"; echo "despues: $(uptime)"
  echo "### log"; grep -E 'build [0-9]|model buffer size|KV buffer size|compute buffer size|llama_context: n_ctx |n_ctx_seq|n_seq_max|n_slots|flash_attn' "$LOG" | cut -c1-400
  echo "### fin"; } > "$SALIDA/captura.txt"
exit $CODIGO
