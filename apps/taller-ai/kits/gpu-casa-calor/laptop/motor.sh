#!/usr/bin/env bash
# Arranca (y para) el motor que eligió la estación 6, para una corrida larga de la estación 7 de «Tu GPU en casa». Es el
# motor.sh de la estación 6 con dos cambios: la configuración se llama <motor>-<lugares> (llama-8, llama-4, vllm-4…) y la
# captura lleva el nombre de la corrida (base, ventilada, ajustada). Corre en Ubuntu (WSL2) de la laptop; se lanza desde tu
# Mac (mac/calor.sh lo hace por ti):
#   ssh laptop-dojo 'bash ~/dojo/calor/laptop/motor.sh arrancar llama-8 base'   # llama-server: 8 slots de 2,048 (-c 16384)
#   ssh laptop-dojo 'bash ~/dojo/calor/laptop/motor.sh arrancar vllm-4 ajustada' # vLLM: 4,096 tokens, 4 a la vez, 90 % de la VRAM
#   ssh laptop-dojo 'bash ~/dojo/calor/laptop/motor.sh parar'
#   ssh laptop-dojo 'bash ~/dojo/calor/laptop/motor.sh estado'
# El motor escucha SOLO en 127.0.0.1:8000 de la laptop: tu Mac llega por un túnel de SSH (8700 → 8000).
# Deja ~/dojo/calor/capturas/<corrida>.txt: la VRAM que ve Windows, el comando, cuánto tardó en arrancar y las líneas del log
# que importan. Antes: la estación 2 (Docker Engine con el NVIDIA Container Toolkit) y, para llama-*, el GGUF (laptop/bajar.sh q4).
set -euo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
ACCION="${1:-}"
CONFIG="${2:-}"
CORRIDA="${3:-$CONFIG}"
NOMBRE="dojo-motor"                                   # un solo motor a la vez: la VRAM es una
SMI_WIN="$(command -v nvidia-smi.exe || echo /mnt/c/Windows/System32/nvidia-smi.exe)"
CONSULTA="--query-gpu=name,memory.total,memory.used,driver_version --format=csv,noheader"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
# shellcheck disable=SC2086
windows() { (cd /mnt/c && "$SMI_WIN" $CONSULTA 2>&1) | tr -d '\r' || echo "[nvidia-smi.exe no respondió]"; }
PATRONES='n_ctx +=|n_ctx_seq|n_seq_max|n_slots|kv_unified|max_num_seqs|API server version|version [0-9]|build [0-9]|attention backend|Model loading took|KV cache size|[Mm]aximum concurrency|model buffer size|KV buffer size|offloaded|[Ee]rror|out of memory|OutOfMemory'

[ -f "$KIT/caso.env" ] || { echo "no encuentro $KIT/caso.env: copia el kit desde la Mac (el README)"; exit 1; }
command -v docker >/dev/null || { echo "no hay docker en WSL: es la estación 2 (wsl/instalar.sh)"; exit 1; }
VLLM="$(leer VLLM_IMAGEN)"; LLAMA="$(leer LLAMA_IMAGEN)"
UTIL="$(leer UTIL)"; CONTEXTO="$(leer CONTEXTO)"; ESPERA="$(leer ESPERA_S)"
mkdir -p "$KIT/capturas" "$KIT/cache/hf" "$KIT/cache/nv" "$KIT/modelos"

if [ "$ACCION" = estado ]; then
  docker ps -a --filter "name=^${NOMBRE}$" --format '{{.Names}} {{.Status}} {{.Image}}'
  curl -s --max-time 3 http://127.0.0.1:8000/v1/models || echo "(nadie contesta en 127.0.0.1:8000)"
  exit 0
fi

if [ "$ACCION" = parar ]; then
  ACTUAL="$(cat "$KIT/capturas/.actual" 2>/dev/null || true)"
  [ -n "$ACTUAL" ] || { echo "no hay ninguna captura abierta (¿ya paraste?)"; docker rm -f "$NOMBRE" >/dev/null 2>&1 || true; exit 0; }
  CAP="$KIT/capturas/$ACTUAL.txt"
  { echo "### windows-despues"; windows
    echo "### log"; docker logs "$NOMBRE" 2>&1 | grep -E "$PATRONES" | cut -c1-400 | head -n 80
    echo "### fin"; } >> "$CAP"
  docker rm -f "$NOMBRE" >/dev/null
  rm -f "$KIT/capturas/.actual"
  echo "Listo: $CAP (el motor quedó apagado)."
  exit 0
fi

[ "$ACCION" = arrancar ] || { echo "uso: bash $0 arrancar <llama-N|vllm-N> [corrida] | parar | estado"; exit 2; }
LUGARES="${CONFIG#*-}"
case "$LUGARES" in ''|*[!0-9]*) echo "configuración desconocida: «$CONFIG» (llama-N o vllm-N, con N lugares a la vez)"; exit 2 ;; esac
# Lo mismo de la estación 6: --dtype half (Turing no tiene BF16), el razonamiento de Qwen3 apagado, cache de prefijos prendida.
VLLM_COMUN=(--host 0.0.0.0 --port 8000 --served-model-name "$CONFIG" --dtype "$(leer VLLM_DTYPE)"
            --reasoning-parser qwen3 --default-chat-template-kwargs '{"enable_thinking": false}')
AWQ=(serve Qwen/Qwen3-4B-AWQ --revision "$(leer REV_4B_AWQ)")
AJUSTE=(--max-model-len "$CONTEXTO" --gpu-memory-utilization "$UTIL")
# --metrics: sin él, llama-server no publica /metrics y el registrador no tiene contador de tokens.
LLAMA_COMUN=(-m "/modelos/$(leer GGUF_Q4)" --alias "$CONFIG" --host 0.0.0.0 --port 8000 -ngl 99 -fa on --reasoning off --metrics -lv 4)
case "$CONFIG" in
  vllm-*)  IMAGEN="$VLLM";  ARGS=("${AWQ[@]}" "${AJUSTE[@]}" --max-num-seqs "$LUGARES" "${VLLM_COMUN[@]}") ;;
  llama-*) # el contexto por lugar, como en la estación 6: llama-2 → 4,096; llama-8 (y llama-4) → 2,048 (caso.env)
           if [ "$LUGARES" -le "$(leer SEQS_SEGURO)" ]; then SLOT="$(leer CTX_SLOT_SEGURO)"; else SLOT="$(leer CTX_SLOT_APUESTA)"; fi
           IMAGEN="$LLAMA"; ARGS=("${LLAMA_COMUN[@]}" -np "$LUGARES" -c $(( LUGARES * SLOT ))) ;;
  *) echo "configuración desconocida: «$CONFIG» (llama-N o vllm-N)"; exit 2 ;;
esac
if [ "$IMAGEN" = "$LLAMA" ] && [ ! -f "$KIT/modelos/$(leer GGUF_Q4)" ]; then
  echo "falta modelos/$(leer GGUF_Q4): bash $KIT/laptop/bajar.sh q4 (o cópialo de ~/dojo/servir/modelos/)"; exit 1
fi
if docker ps -a --format '{{.Names}}' | grep -qx "$NOMBRE"; then
  echo "ya hay un motor ($(docker ps -a --filter "name=^${NOMBRE}$" --format '{{.Image}} {{.Status}}')): bash $0 parar, y vuelve a arrancar"; exit 1
fi
docker image inspect "$IMAGEN" >/dev/null 2>&1 || docker pull "$IMAGEN" >&2

CAP="$KIT/capturas/$CORRIDA.txt"
echo "$CORRIDA" > "$KIT/capturas/.actual"
# -p 127.0.0.1:8000:8000: el puerto solo en la laptop (nunca 8000:8000, que lo abre a toda la red).
RUN=(docker run -d --name "$NOMBRE" --gpus all --ipc=host -p 127.0.0.1:8000:8000
     -v "$KIT/cache/hf":/root/.cache/huggingface -v "$KIT/modelos":/modelos:ro -e VLLM_NO_USAGE_STATS=1 -e DO_NOT_TRACK=1)
if [ "$IMAGEN" = "$VLLM" ]; then
  RUN+=(--entrypoint vllm)
else
  RUN+=(-e CUDA_CACHE_PATH=/cache/nv -e CUDA_CACHE_MAXSIZE=4294967296 -v "$KIT/cache/nv":/cache/nv)
fi
{ echo "# captura | motor.sh v3 | $CORRIDA | $(date -Iseconds) | $(hostname)"
  echo
  echo "### config"; echo "config=$CONFIG corrida=$CORRIDA imagen=$IMAGEN a_la_vez=$LUGARES"
  echo "### comando"; printf '%q ' "${RUN[@]}" "$IMAGEN" "${ARGS[@]}"; echo
  echo "### windows-antes"; windows; } > "$CAP"

T0=$(date +%s)
"${RUN[@]}" "$IMAGEN" "${ARGS[@]}" >/dev/null
echo "== esperando a que conteste /v1/models (hasta ${ESPERA} s)" >&2
ESTADO=no-arranco
while [ $(( $(date +%s) - T0 )) -lt "$ESPERA" ]; do
  if curl -sf --max-time 3 http://127.0.0.1:8000/v1/models >/dev/null; then ESTADO=listo; break; fi
  [ "$(docker inspect -f '{{.State.Running}}' "$NOMBRE" 2>/dev/null)" = true ] || break
  sleep 5
done
SEG=$(( $(date +%s) - T0 ))
if [ "$ESTADO" = listo ]; then
  { echo "### arranque"; echo "estado=listo segundos=$SEG"
    echo "### windows-arriba"; windows; } >> "$CAP"
  echo "Arriba: $CONFIG en 127.0.0.1:8000 de la laptop ($SEG s)." >&2
  exit 0
fi
CODIGO="$(docker inspect -f '{{.State.ExitCode}}' "$NOMBRE" 2>/dev/null || echo '?')"
{ echo "### arranque"; echo "estado=no-arranco segundos=$SEG codigo=$CODIGO"
  echo "### log"; docker logs "$NOMBRE" 2>&1 | grep -E "$PATRONES" | cut -c1-400 | head -n 80
  echo "### error"; docker logs "$NOMBRE" 2>&1 | tail -n 25 | cut -c1-400
  echo "### fin"; } >> "$CAP"
docker rm -f "$NOMBRE" >/dev/null
rm -f "$KIT/capturas/.actual"
cat "$CAP"
echo "$CONFIG no arrancó (en ${SEG} s). La captura está en $CAP: lee su sección error." >&2
exit 3
