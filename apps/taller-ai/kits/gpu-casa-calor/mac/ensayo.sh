#!/usr/bin/env bash
# El ensayo en tu Mac (estación 7 de «Tu GPU en casa»): el MISMO camino del contador de tokens que en la laptop, en chico.
# llama-server de Homebrew sirve el GGUF de la estación 6 en la GPU de tu Mac (4 slots de 2,048), laptop/registrador.sh lo
# lee cada segundo en modo «sin sensores» (tu Mac no tiene nvidia-smi: solo el contador de tokens y el de pasos), y
# mundo/sostenida.py le manda 4 personas a la vez durante 90 s. Prueba de verdad: que /metrics se lee, que el contador sube,
# que las marcas de fase y las lecturas usan el mismo reloj, y que tu curva.py saca tokens/s de ahí.
#   bash mac/ensayo.sh            # ≈ 2 min → corridas/mac-ensayo/ (registro.txt, carga.json, captura.txt, llama-server.log)
# Antes: brew install llama.cpp y el GGUF en modelos/ (bash laptop/bajar.sh q4, o cópialo de la estación 6).
set -uo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KIT" || exit 1
leer() { grep -m1 "^$1=" caso.env | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
PUERTO=8601
SLOTS=4
CTX="$(leer CTX_SLOT_APUESTA)"   # 4 lugares: más que SEQS_SEGURO, así que 2,048 cada uno (caso.env)
REPOSO=10
CARGA_MIN=1.5
ENFRIAR=15
command -v llama-server >/dev/null || { echo "✗ no hay llama-server: brew install llama.cpp"; exit 1; }
M="modelos/$(leer GGUF_Q4)"
[ -f "$M" ] || { echo "✗ falta $M: bash laptop/bajar.sh q4 (≈ 2.5 GB)"; exit 1; }
if curl -sf --max-time 2 "http://127.0.0.1:$PUERTO/health" >/dev/null; then echo "✗ ya hay algo en el puerto $PUERTO"; exit 1; fi
SALIDA=corridas/mac-ensayo
rm -rf "$SALIDA"; mkdir -p "$SALIDA"
LOG="$SALIDA/llama-server.log"
echo "== llama-server en tu Mac: $M, $SLOTS slots de $CTX tokens, con /metrics"
llama-server -m "$M" --alias mac-llama-4 --host 127.0.0.1 --port $PUERTO -np $SLOTS -c $(( SLOTS * CTX )) -ngl 99 -fa on \
  --reasoning off --metrics -lv 4 > "$LOG" 2>&1 &
SERVIDOR=$!
REG="bash laptop/registrador.sh"
trap 'kill $SERVIDOR 2>/dev/null; SENSORES=no $REG parar >/dev/null 2>&1' EXIT
for _ in $(seq 1 120); do curl -sf --max-time 2 "http://127.0.0.1:$PUERTO/health" >/dev/null && break; sleep 0.5; done
echo "== el registrador, sin sensores (cada $(leer MUESTREO_S) s: el contador de tokens y el de pasos de /metrics)"
SENSORES=no URL="http://127.0.0.1:$PUERTO" $REG empezar mac-ensayo mac-llama-4 $SLOTS "tu Mac, sin sensores de GPU"
sleep $REPOSO
$REG marcar carga
CARGA_ANTES="$(uptime)"
python3 mundo/sostenida.py --corrida mac-ensayo --config mac-llama-4 --personas $SLOTS --minutos $CARGA_MIN \
  --url "http://127.0.0.1:$PUERTO/v1" --salida "$SALIDA"
CODIGO=$?
$REG marcar fin-carga
kill $SERVIDOR 2>/dev/null; wait $SERVIDOR 2>/dev/null
sleep $ENFRIAR
$REG parar
trap - EXIT
cp registros/mac-ensayo.txt "$SALIDA/registro.txt"
{ echo "# captura | motor.sh v3 | mac-ensayo | $(date -Iseconds) | tu-mac"; echo
  echo "### config"; echo "config=mac-llama-4 corrida=mac-ensayo imagen=llama-server-$(llama-server --version 2>&1 | grep -m1 '^version' | cut -d' ' -f2) a_la_vez=$SLOTS"
  echo "### arranque"; echo "estado=listo segundos=0"
  echo "### mac-ocupada"; echo "antes: $CARGA_ANTES"; echo "despues: $(uptime)"
  echo "### log"; grep -E 'build [0-9]|KV buffer size|n_slots|n_ctx_seq' "$LOG" | cut -c1-300
  echo "### fin"; } > "$SALIDA/captura.txt"
exit $CODIGO
