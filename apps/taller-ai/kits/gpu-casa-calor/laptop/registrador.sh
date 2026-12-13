#!/usr/bin/env bash
# El registrador de la estación 7 de «Tu GPU en casa»: cada MUESTREO_S segundos (1) anota en UNA línea, con el reloj de WSL,
# el contador de tokens escritos del motor (/metrics) y lo que dice nvidia-smi.exe de Windows (temperatura, reloj, potencia,
# su límite, utilización, estado de energía y los motivos de freno). Mismo reloj, misma línea: así la curva de tokens/s y la
# de temperatura se pueden poner una contra otra sin adivinar cuál segundo es cuál.
# Corre en Ubuntu (WSL2) de la laptop; mac/calor.sh lo lanza por SSH:
#   bash ~/dojo/calor/laptop/registrador.sh empezar base llama-8 8 "mesa, 24 °C"   # queda corriendo en segundo plano
#   bash ~/dojo/calor/laptop/registrador.sh marcar carga                           # una marca de fase, con este mismo reloj
#   bash ~/dojo/calor/laptop/registrador.sh marcar fin-carga
#   bash ~/dojo/calor/laptop/registrador.sh parar                                  # → ~/dojo/calor/registros/base.txt
#   bash ~/dojo/calor/laptop/registrador.sh estado
# Por qué nvidia-smi.exe y no el nvidia-smi de WSL: dentro de WSL, nvidia-smi no da la utilización (NVIDIA lo dice en su guía
# de CUDA en WSL) y en laptops a veces tampoco la potencia; el de Windows lo da todo (lo vio la estación 2).
# SENSORES=no: sin nvidia-smi (solo el contador de tokens). Lo usa mac/ensayo.sh en tu Mac, que no tiene GPU NVIDIA.
# Si se va la luz (la laptop no tiene batería), lo anotado hasta ese segundo queda en registros/<corrida>.crudo: al volver,
# «parar» arma el registro con lo que haya, y el análisis dice que la corrida se cortó.
set -uo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
DIR="$KIT/registros"
ACCION="${1:-}"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
SMI_WIN="$(command -v nvidia-smi.exe || echo /mnt/c/Windows/System32/nvidia-smi.exe)"
win() { (cd /mnt/c && "$SMI_WIN" "$@" 2>&1) | tr -d '\r'; }
URL="${URL:-http://127.0.0.1:8000}"
SENSORES="${SENSORES:-si}"
# La hora con milisegundos: GNU date sabe %N; el date de macOS no (el ensayo de tu Mac usa perl, que viene con macOS).
case "$(date +%s.%3N)" in
  *[!0-9.]*) ahora() { perl -MTime::HiRes=time -e 'printf "%.3f\n", time'; } ;;
  *) ahora() { date +%s.%3N; } ;;
esac
# Los campos, en el orden en que quedan en cada línea. clocks_event_reasons.active es una máscara de bits (0x…): cada bit,
# un motivo de freno (mundo/comun.py → FRENOS_BITS). Antes del driver 530 se llamaba clocks_throttle_reasons.active.
CAMPOS="timestamp,temperature.gpu,clocks.sm,clocks.max.sm,power.draw,power.limit,utilization.gpu,pstate,fan.speed,clocks_event_reasons.active"
LIMITES="name,power.limit,enforced.power.limit,power.default_limit,power.min_limit,power.max_limit"
mkdir -p "$DIR"

# El contador de tokens del motor: la suma de todas sus series en /metrics (vLLM pone etiquetas; llama.cpp no).
contador() {
  curl -s --max-time 0.5 "$URL/metrics" 2>/dev/null | awk -v n="$1" '
    index($1, n) == 1 && (length($1) == length(n) || substr($1, length(n) + 1, 1) == "{") { s += $NF; f = 1 }
    END { if (f) printf "%.0f", s }'
}

bucle() {   # $1 corrida, $2 contador, $3 consulta de nvidia-smi, $4 contador de pasos (vacío en vLLM)
  local t tok pasos gpu inicio dormir
  while [ ! -f "$DIR/.parar" ]; do
    inicio="$(ahora)"
    tok="$(contador "$2")"
    if [ -n "$4" ]; then pasos="$(contador "$4")"; else pasos=""; fi
    if [ "$SENSORES" = si ]; then gpu="$(win --query-gpu="$3" --format=csv,noheader | head -n 1)"; else gpu=""; fi
    t="$inicio"
    if [ "$SENSORES" = si ]; then echo "$t,$tok,$pasos,$gpu"; else echo "$t,$tok,$pasos"; fi >> "$DIR/$1.crudo"
    dormir="$(awk -v a="$inicio" -v b="$(ahora)" -v m="$(leer MUESTREO_S)" 'BEGIN { d = m - (b - a); if (d < 0.05) d = 0.05; printf "%.3f", d }')"
    sleep "$dormir"
  done
}

case "$ACCION" in
  empezar)
    CORRIDA="${2:?uso: empezar <corrida> <config> <a_la_vez> [nota]}"; CONFIG="${3:?falta la configuración (llama-8…)}"; A_LA_VEZ="${4:?faltan las personas a la vez}"
    NOTA="${5:-}"
    if [ -f "$DIR/.actual" ] && kill -0 "$(cat "$DIR/.pid" 2>/dev/null)" 2>/dev/null; then
      echo "ya hay un registro corriendo ($(cat "$DIR/.actual")): bash $0 parar"; exit 1
    fi
    # El contador de tokens del motor y, en llama.cpp, el de pasos de la GPU: llamacpp:tokens_predicted_total sube hasta que
    # TERMINA cada respuesta (a saltos); llamacpp:n_decode_total sube en cada paso (un token para cada lugar ocupado).
    case "$CONFIG" in vllm-*) CONT="$(leer CONTADOR_VLLM)"; PASOS="" ;; *) CONT="$(leer CONTADOR_LLAMA)"; PASOS="$(leer PASOS_LLAMA)" ;; esac
    Q="$CAMPOS"
    if [ "$SENSORES" = si ]; then
      [ -x "$SMI_WIN" ] || { echo "no encuentro nvidia-smi.exe ($SMI_WIN): ¿estás en WSL con el driver de Windows?"; exit 1; }
      # Se pregunta al nvidia-smi de Windows qué nombre conoce, en vez de suponerlo (como en la estación 2).
      win --help-query-gpu | grep -q 'clocks_event_reasons.active' || Q="${Q//clocks_event_reasons/clocks_throttle_reasons}"
    fi
    rm -f "$DIR/.parar" "$DIR/$CORRIDA.crudo" "$DIR/$CORRIDA.fases"
    echo "$CORRIDA" > "$DIR/.actual"
    { echo "corrida=$CORRIDA config=$CONFIG a_la_vez=$A_LA_VEZ contador=$CONT pasos=${PASOS:--} muestreo_s=$(leer MUESTREO_S) sensores=$SENSORES"
      echo "nota=$NOTA"; echo "inicio=$(date -Iseconds 2>/dev/null || date +%Y-%m-%dT%H:%M:%S%z)"; echo "consulta=$Q"; } > "$DIR/$CORRIDA.meta"
    if [ "$SENSORES" = si ]; then
      { echo "t,tokens,pasos,$(win --query-gpu="$Q" --format=csv | head -n 1)"; } > "$DIR/$CORRIDA.crudo"
      { win --query-gpu="$LIMITES" --format=csv; } > "$DIR/$CORRIDA.gpu"
      { (cd /mnt/c && powercfg.exe /getactivescheme 2>&1) | tr -d '\r'; } > "$DIR/$CORRIDA.energia"
    else
      echo "t,tokens,pasos" > "$DIR/$CORRIDA.crudo"
      echo "(sin sensores)" > "$DIR/$CORRIDA.gpu"; echo "(sin sensores)" > "$DIR/$CORRIDA.energia"
    fi
    echo "reposo $(ahora)" > "$DIR/$CORRIDA.fases"
    nohup bash "$0" _bucle "$CORRIDA" "$CONT" "$Q" "$PASOS" > "$DIR/$CORRIDA.log" 2>&1 &
    echo $! > "$DIR/.pid"
    echo "registrando $CORRIDA cada $(leer MUESTREO_S) s (contador $CONT, sensores=$SENSORES): $DIR/$CORRIDA.crudo"
    ;;
  _bucle)
    bucle "$2" "$3" "$4" "${5:-}"
    ;;
  marcar)
    F="${2:?uso: marcar <carga|fin-carga>}"
    C="$(cat "$DIR/.actual" 2>/dev/null)" || { echo "no hay registro corriendo"; exit 1; }
    echo "$F $(ahora)" >> "$DIR/$C.fases"
    echo "$C: $F"
    ;;
  parar)
    C="$(cat "$DIR/.actual" 2>/dev/null)" || { echo "no hay registro abierto"; exit 1; }
    echo "fin $(ahora)" >> "$DIR/$C.fases"
    touch "$DIR/.parar"
    PID="$(cat "$DIR/.pid" 2>/dev/null || true)"
    for _ in 1 2 3 4 5 6 7 8 9 10; do kill -0 "$PID" 2>/dev/null || break; sleep 0.5; done
    kill "$PID" 2>/dev/null || true
    SALIDA="$DIR/$C.txt"
    MAQ="$(hostname)"
    { echo "# registro | registrador.sh v1 | $C | $(grep '^inicio=' "$DIR/$C.meta" | cut -d= -f2) | $MAQ"
      echo
      echo "### corrida"; grep -v '^inicio=' "$DIR/$C.meta"
      echo "### gpu"; cat "$DIR/$C.gpu"
      echo "### energia"; cat "$DIR/$C.energia"
      echo "### fases"; cat "$DIR/$C.fases"
      echo "### registro"; cat "$DIR/$C.crudo"
      echo "### fin"; } > "$SALIDA"
    rm -f "$DIR/.actual" "$DIR/.pid" "$DIR/.parar"
    echo "Listo: $SALIDA ($(( $(wc -l < "$DIR/$C.crudo") - 1 )) lecturas)."
    ;;
  estado)
    C="$(cat "$DIR/.actual" 2>/dev/null || echo ninguno)"
    echo "registro abierto: $C"
    [ "$C" != ninguno ] && { tail -n 2 "$DIR/$C.crudo"; cat "$DIR/$C.fases"; }
    exit 0
    ;;
  *)
    echo "uso: bash $0 empezar <corrida> <config> <a_la_vez> [nota] | marcar <fase> | parar | estado"; exit 2 ;;
esac
