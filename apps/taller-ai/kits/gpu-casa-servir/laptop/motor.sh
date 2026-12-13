#!/usr/bin/env bash
# Arranca (y para) un motor de LLM en la GPU de la laptop para VARIAS personas a la vez, una configuración a la vez
# (estación 6 de «Tu GPU en casa»). Corre en Ubuntu (WSL2) de la laptop; se lanza desde tu Mac (mac/carga.sh lo hace por ti):
#   ssh laptop-dojo 'bash ~/dojo/servir/laptop/motor.sh arrancar vllm-omision'  # vLLM sin ajustar: NO arranca, a propósito
#   ssh laptop-dojo 'bash ~/dojo/servir/laptop/motor.sh arrancar vllm-2'        # vLLM: 4,096 tokens, 2 a la vez, 90 % de la VRAM
#   ssh laptop-dojo 'bash ~/dojo/servir/laptop/motor.sh arrancar vllm-8'        # lo mismo con 8 a la vez (la apuesta)
#   ssh laptop-dojo 'bash ~/dojo/servir/laptop/motor.sh arrancar llama-2'       # llama-server: 2 slots de 4,096 (-c 8192)
#   ssh laptop-dojo 'bash ~/dojo/servir/laptop/motor.sh arrancar llama-8'       # llama-server: 8 slots de 2,048 (-c 16384)
#   ssh laptop-dojo 'bash ~/dojo/servir/laptop/motor.sh parar'                  # cierra la captura y quita el contenedor
#   ssh laptop-dojo 'bash ~/dojo/servir/laptop/motor.sh estado'
# El motor escucha SOLO en 127.0.0.1:8000 de la laptop: tu Mac llega por un túnel de SSH (8500 → 8000). Sin llave y sin
# cifrado, un LLM abierto a la red de la casa lo usa cualquiera que esté en ella (abrirlo bien es la estación 8).
# Deja ~/dojo/servir/capturas/<config>.txt: la VRAM que ve Windows antes, con el motor arriba y después de la carga, el
# comando, cuánto tardó en arrancar y las líneas del log que dicen cuánta memoria usó y cuántas conversaciones caben.
# Antes: la estación 2 (Docker Engine con el NVIDIA Container Toolkit) y, para llama-*, el GGUF (bash laptop/bajar.sh q4).
set -euo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
ACCION="${1:-}"
CONFIG="${2:-}"
NOMBRE="dojo-motor"                                   # un solo motor a la vez: la VRAM es una
SMI_WIN="$(command -v nvidia-smi.exe || echo /mnt/c/Windows/System32/nvidia-smi.exe)"
CONSULTA="--query-gpu=name,memory.total,memory.used,driver_version --format=csv,noheader"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
# shellcheck disable=SC2086
windows() { "$SMI_WIN" $CONSULTA 2>&1 | tr -d '\r' || echo "[nvidia-smi.exe no respondió]"; }
# Las líneas del log que se quedan en la captura: versión, backend de atención, kernel de AWQ, memoria (pesos, KV cache,
# buffers) y los errores que esta estación sabe leer. Son pocas a propósito: el log de DEBUG trae miles.
PATRONES='n_ctx +=|n_ctx_seq|n_seq_max|n_slots|kv_unified|max_num_seqs|API server version|version [0-9]|build [0-9]|attention backend|AutoAWQMarlin|unoptimized AWQ|Falling back|[Ee]xtensible|Model loading took|Available KV cache memory|KV cache size|[Mm]aximum concurrency|model buffer size|KV buffer size|compute buffer size|offloaded|flash_attn|n_ctx +=|[Ee]rror|out of memory|OutOfMemory|Free memory on device|less than desired|maximum context length|exceeds the available context|Bfloat16|compute capability'

[ -f "$KIT/caso.env" ] || { echo "no encuentro $KIT/caso.env: copia el kit desde la Mac (el paso 5 del README)"; exit 1; }
command -v docker >/dev/null || { echo "no hay docker en WSL: es la estación 2 (wsl/instalar.sh)"; exit 1; }
VLLM="$(leer VLLM_IMAGEN)"; LLAMA="$(leer LLAMA_IMAGEN)"
UTIL="$(leer UTIL)"; CONTEXTO="$(leer CONTEXTO)"; ESPERA="$(leer ESPERA_S)"
SEGURO="$(leer SEQS_SEGURO)"; APUESTA="$(leer SEQS_APUESTA)"; SLOT_SEGURO="$(leer CTX_SLOT_SEGURO)"; SLOT_APUESTA="$(leer CTX_SLOT_APUESTA)"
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
    echo "### log"; docker logs "$NOMBRE" 2>&1 | grep -E "$PATRONES" | cut -c1-400 | head -n 120
    echo "### fin"; } >> "$CAP"
  docker rm -f "$NOMBRE" >/dev/null
  rm -f "$KIT/capturas/.actual"
  echo "Listo: $CAP (el motor quedó apagado). En tu Mac: scp laptop-dojo:~/dojo/servir/capturas/$ACTUAL.txt entrada/$ACTUAL/captura.txt"
  exit 0
fi

[ "$ACCION" = arrancar ] || { echo "uso: bash $0 arrancar <vllm-omision|vllm-2|vllm-8|llama-2|llama-8> | parar | estado"; exit 2; }
# vLLM, lo de siempre: --dtype half porque Turing (cc 7.5) no tiene BF16, y el razonamiento de Qwen3 apagado (como en IA
# Privada). La cache de prefijos se queda PRENDIDA (la de omisión): en el aula, todas las preguntas empiezan con el mismo
# prompt de sistema, y leerlo una vez para todos es justo lo que se quiere de un servidor.
VLLM_COMUN=(--host 0.0.0.0 --port 8000 --served-model-name "$CONFIG" --dtype "$(leer VLLM_DTYPE)"
            --reasoning-parser qwen3 --default-chat-template-kwargs '{"enable_thinking": false}')
AWQ=(serve Qwen/Qwen3-4B-AWQ --revision "$(leer REV_4B_AWQ)")
# Los tres ajustes: --max-model-len (los tokens de UNA conversación), --gpu-memory-utilization (la parte de TODA la VRAM que
# se presupuesta) y --max-num-seqs (cuántas conversaciones pasan a la vez; las demás esperan en fila).
AJUSTE=(--max-model-len "$CONTEXTO" --gpu-memory-utilization "$UTIL")
# llama-server: -ngl 99 todas las capas en la GPU; -fa on flash attention (en llama.cpp sí usa los Tensor Cores de Turing);
# -np los slots (lugares a la vez); -c el contexto TOTAL, que se reparte entre los slots (cada slot recibe -c ÷ -np);
# --metrics para que /metrics diga cuántas procesa y cuántas esperan; -lv 4 para que el log diga n_ctx, slots y memoria.
LLAMA_COMUN=(-m "/modelos/$(leer GGUF_Q4)" --alias "$CONFIG" --host 0.0.0.0 --port 8000 -ngl 99 -fa on --reasoning off --metrics -lv 4)
case "$CONFIG" in
  # Sin ajustar: vLLM toma el contexto del modelo (40,960 tokens) y, en 0.35.0, toda la memoria que mide libre.
  vllm-omision) IMAGEN="$VLLM"; A_LA_VEZ=omision; CTX=40960; U=omision; ARGS=("${AWQ[@]}" "${VLLM_COMUN[@]}") ;;
  vllm-2)       IMAGEN="$VLLM"; A_LA_VEZ="$SEGURO"; CTX="$CONTEXTO"; ARGS=("${AWQ[@]}" "${AJUSTE[@]}" --max-num-seqs "$SEGURO" "${VLLM_COMUN[@]}") ;;
  vllm-8)       IMAGEN="$VLLM"; A_LA_VEZ="$APUESTA"; CTX="$CONTEXTO"; ARGS=("${AWQ[@]}" "${AJUSTE[@]}" --max-num-seqs "$APUESTA" "${VLLM_COMUN[@]}") ;;
  llama-2)      IMAGEN="$LLAMA"; A_LA_VEZ="$SEGURO"; CTX="$SLOT_SEGURO"; ARGS=("${LLAMA_COMUN[@]}" -np "$SEGURO" -c $(( SEGURO * SLOT_SEGURO ))) ;;
  llama-8)      IMAGEN="$LLAMA"; A_LA_VEZ="$APUESTA"; CTX="$SLOT_APUESTA"; ARGS=("${LLAMA_COMUN[@]}" -np "$APUESTA" -c $(( APUESTA * SLOT_APUESTA ))) ;;
  *) echo "configuración desconocida: «$CONFIG» (vllm-omision, vllm-2, vllm-8, llama-2, llama-8)"; exit 2 ;;
esac
if [ "$IMAGEN" = "$LLAMA" ] && [ ! -f "$KIT/modelos/$(leer GGUF_Q4)" ]; then
  echo "falta modelos/$(leer GGUF_Q4): bash $KIT/laptop/bajar.sh q4 (≈ 2.5 GB, una vez)"; exit 1
fi

if docker ps -a --format '{{.Names}}' | grep -qx "$NOMBRE"; then
  echo "ya hay un motor ($(docker ps -a --filter "name=^${NOMBRE}$" --format '{{.Image}} {{.Status}}')): bash $0 parar, y vuelve a arrancar"; exit 1
fi
echo "== la imagen $IMAGEN (la primera vez baja varios GB: vLLM ≈ 10, llama.cpp ≈ 2)" >&2
docker image inspect "$IMAGEN" >/dev/null 2>&1 || docker pull "$IMAGEN" >&2

CAP="$KIT/capturas/$CONFIG.txt"
echo "$CONFIG" > "$KIT/capturas/.actual"
# -p 127.0.0.1:8000:8000: el puerto solo en la laptop (nunca 8000:8000, que lo abre a toda la red).
# --ipc=host: vLLM usa memoria compartida entre sus procesos. -v …/hf: los pesos que baja vLLM se quedan para la próxima vez.
RUN=(docker run -d --name "$NOMBRE" --gpus all --ipc=host -p 127.0.0.1:8000:8000
     -v "$KIT/cache/hf":/root/.cache/huggingface -v "$KIT/modelos":/modelos:ro -e VLLM_NO_USAGE_STATS=1 -e DO_NOT_TRACK=1)
# vLLM: VLLM_LOGGING_LEVEL=DEBUG porque las dos líneas que dicen CON QUÉ corre (el backend de atención y el kernel de AWQ)
# solo salen en DEBUG. llama.cpp: su código para Turing viene como PTX y el driver lo compila al primer arranque (minutos);
# CUDA_CACHE_PATH en cache/nv guarda lo compilado para la siguiente vez.
if [ "$IMAGEN" = "$VLLM" ]; then
  RUN+=(--entrypoint vllm -e VLLM_LOGGING_LEVEL=DEBUG)
else
  RUN+=(-e CUDA_CACHE_PATH=/cache/nv -e CUDA_CACHE_MAXSIZE=4294967296 -v "$KIT/cache/nv":/cache/nv)
fi
{ echo "# captura | motor.sh v2 | $CONFIG | $(date -Iseconds) | $(hostname)"
  echo
  echo "### config"; echo "config=$CONFIG imagen=$IMAGEN util=${U:-$UTIL} a_la_vez=$A_LA_VEZ contexto=$CTX"
  echo "### comando"; printf '%q ' "${RUN[@]}" "$IMAGEN" "${ARGS[@]}"; echo
  echo "### windows-antes"; windows; } > "$CAP"

T0=$(date +%s)
"${RUN[@]}" "$IMAGEN" "${ARGS[@]}" >/dev/null
echo "== esperando a que conteste /v1/models (hasta ${ESPERA} s: la primera vez baja el modelo)" >&2
ESTADO=no-arranco
while [ $(( $(date +%s) - T0 )) -lt "$ESPERA" ]; do
  if curl -sf --max-time 3 http://127.0.0.1:8000/v1/models >/dev/null; then ESTADO=listo; break; fi
  [ "$(docker inspect -f '{{.State.Running}}' "$NOMBRE" 2>/dev/null)" = true ] || break
  sleep 5
done
SEG=$(( $(date +%s) - T0 ))
if [ "$ESTADO" = listo ]; then
  sleep 3   # que termine de reservar lo suyo
  { echo "### arranque"; echo "estado=listo segundos=$SEG"
    echo "### windows-arriba"; windows; } >> "$CAP"
  cat "$CAP"
  echo >&2
  echo "Arriba: $CONFIG en 127.0.0.1:8000 de la laptop. Carga desde tu Mac (mac/carga.sh lo hace) y luego: bash $0 parar" >&2
  exit 0
fi
CODIGO="$(docker inspect -f '{{.State.ExitCode}}' "$NOMBRE" 2>/dev/null || echo '?')"
{ echo "### arranque"; echo "estado=no-arranco segundos=$SEG codigo=$CODIGO"
  echo "### windows-despues"; windows
  echo "### log"; docker logs "$NOMBRE" 2>&1 | grep -E "$PATRONES" | cut -c1-400 | head -n 120
  echo "### error"; docker logs "$NOMBRE" 2>&1 | tail -n 25 | cut -c1-400
  echo "### fin"; } >> "$CAP"
docker rm -f "$NOMBRE" >/dev/null
rm -f "$KIT/capturas/.actual"
cat "$CAP"
echo >&2
echo "$CONFIG no arrancó (en ${SEG} s). La captura está en $CAP: lee su sección error." >&2
exit 3
