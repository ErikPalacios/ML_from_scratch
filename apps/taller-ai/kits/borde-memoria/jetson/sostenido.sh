#!/usr/bin/env bash
# Energía y calor sostenidos: la pipeline de la estación 3 con la cámara durante MINUTOS_SOSTENIDO minutos (10) en un modo de
# energía y con o sin ventilador, con registrar.py anotando tegrastats cada segundo. Al final lo deja todo como estaba (modo 0,
# jetson_clocks --restore, el ventilador como estaba) aunque se corte con Ctrl+C. Corre en la Jetson, en ~/dojo/memoria/.
#   ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 0 si'            # MAXN (10 W) con ventilador · ≈ 12 min + enfriar
#   ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 1 no'            # 5 W sin ventilador
#   ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 0 si --clocks'   # MAXN con jetson_clocks (frecuencias fijas al máximo)
#   bash sostenido.sh 0 si --simular                                       # solo dice qué haría (sin sudo, sin cámara)
# Opciones: --minutos N, --sin-esperar (no espera a que se enfríe: la corrida no se puede comparar con las otras); para probar
# el script (en el contenedor de la Mac): --segundos N y --reposo N en lugar de los minutos y el reposo de caso.env.
#
# Qué hace, en orden:
#   1. guarda cómo estaba: nvpmodel -q, el ventilador (target_pwm) y, con --clocks, jetson_clocks --store;
#   2. enfría: ventilador al máximo hasta que la temperatura más alta (CPU-therm o GPU-therm) baje de TEMP_INICIO_MAX, o hasta
#      ENFRIAR_S segundos (si no baja, no corre: las corridas tienen que empezar igual para compararse);
#   3. pone el modo (sudo nvpmodel -m N), --clocks (sudo jetson_clocks) y el ventilador (255 = al máximo, 0 = parado);
#   4. arranca registrar.py, espera REPOSO_S en reposo (la temperatura de inicio) y corre camara.py con la cámara;
#   5. vigila cada 5 s: si la temperatura llega a TEMP_ABORTAR (95 °C, antes del freno de 97) detiene la cámara con Ctrl+C.
#      Sin ventilador puede llegar: es parte de la lección, pero no se cocina la tarjeta;
#   6. al salir (bien, con error o con Ctrl+C), el trap restaura y escribe capturas/sostenido-<etiqueta>.txt y su .csv.
# Pide sudo para nvpmodel, jetson_clocks, el ventilador y dmesg: «ssh -t» para que pregunte la contraseña al inicio; un ciclo en
# segundo plano la mantiene viva (sudo -v cada minuto) hasta el final.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
DOJO="$(dirname "$AQUI")"
CASO="$AQUI/caso.env"; [ -f "$CASO" ] || CASO="$AQUI/../caso.env"
leer() { grep -m1 "^$1=" "$CASO" 2>/dev/null | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
uso() { echo "uso: bash sostenido.sh <modo 0|1> <ventilador si|no> [--clocks] [--minutos N] [--sin-esperar] [--simular]"; exit 2; }
MODO="${1:-}"; VEN="${2:-}"
case "$MODO" in 0|1) ;; *) uso ;; esac
case "$VEN" in si|no) ;; *) uso ;; esac
shift 2
CLOCKS=0; SIMULAR=0; ESPERAR=1; MIN="$(leer MINUTOS_SOSTENIDO)"; MIN="${MIN:-10}"; SEG=""; REPOSO=""
while [ $# -gt 0 ]; do
  case "$1" in
    --clocks) CLOCKS=1 ;;
    --simular) SIMULAR=1 ;;
    --sin-esperar) ESPERAR=0 ;;
    --minutos) MIN="${2:?--minutos pide un número}"; shift ;;
    --segundos) SEG="${2:?--segundos pide un número}"; shift ;;
    --reposo) REPOSO="${2:?--reposo pide un número}"; shift ;;
    *) uso ;;
  esac
  shift
done
# Control de trabajos (job control): sin él, bash hace que lo que corre en segundo plano (&) IGNORE Ctrl+C (SIGINT), y entonces
# «kill -INT» no detendría a camara.py y la cámara quedaría tomada. Con «set -m» cada proceso en segundo plano va en su propio
# grupo y sí recibe el SIGINT que le mandamos.
set -m
TEMP_ABORTAR="$(leer TEMP_ABORTAR)"; TEMP_ABORTAR="${TEMP_ABORTAR:-95}"
TEMP_INICIO_MAX="$(leer TEMP_INICIO_MAX)"; TEMP_INICIO_MAX="${TEMP_INICIO_MAX:-45}"
ENFRIAR_S="$(leer ENFRIAR_S)"; ENFRIAR_S="${ENFRIAR_S:-300}"
REPOSO_S="$(leer REPOSO_S)"; REPOSO_S="${REPOSO:-${REPOSO_S:-60}}"
SEG="${SEG:-$((MIN * 60))}"
# Para probar en el contenedor de la Mac (nunca en la Jetson): otra carpeta de zonas térmicas, otro ventilador y otra cámara.
THERMAL="${DOJO_THERMAL:-/sys/devices/virtual/thermal}"
FAN="${DOJO_FAN:-/sys/devices/pwm-fan}"
CAMCMD="${DOJO_CAMARA:-python3 $DOJO/camara/camara.py}"

ETQ="m${MODO}-$([ "$VEN" = si ] && echo ven || echo sin)$([ "$CLOCKS" = 1 ] && echo -clocks)"
mkdir -p "$AQUI/capturas" "$AQUI/registros"
CAPT="$AQUI/capturas/sostenido-$ETQ.txt"
REG="$AQUI/registros/sostenido-$ETQ"
CAM="$AQUI/registros/sostenido-$ETQ-camara.txt"
CLOCKS_CONF="$AQUI/clocks-antes.conf"
TMP="$(mktemp -d)"
PRE="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("pre","vic"))' "$AQUI/decision.json" 2>/dev/null || echo vic)"
ENG_SHA="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("engine_sha256",""))' "$AQUI/decision.json" 2>/dev/null)"

raiz() {   # un comando con permisos de root, anotado en ### cambios; con --simular, solo se dice
  echo "sudo $*" >> "$TMP/cambios"
  if [ "$SIMULAR" = 1 ]; then echo "+ sudo $*"; return 0; fi
  if [ "$(id -u)" = 0 ]; then "$@"; else sudo -n "$@"; fi
}
escribir() { raiz sh -c "echo $1 > $2"; }          # echo N > archivo de /sys, con permisos de root
leer_sys() { cat "$1" 2>/dev/null || echo "no existe"; }
temp_max() {   # la más alta de CPU-therm y GPU-therm, en milésimas de °C (PMIC-Die no: en la Nano da un valor fijo de 100 °C)
  local m=0 t v z
  for z in "$THERMAL"/thermal_zone*; do
    [ -r "$z/temp" ] || continue
    t="$(cat "$z/type" 2>/dev/null)"
    case "$t" in CPU*|GPU*) ;; *) continue ;; esac   # los frenos (97 / 97.5 °C) son de CPU-therm y GPU-therm; AO y PLL no frenan
    v="$(cat "$z/temp" 2>/dev/null)"; [ -n "$v" ] && [ "$v" -gt "$m" ] && m="$v"
  done
  echo "$m"
}
grados() { awk -v m="$1" 'BEGIN { printf "%.1f", m / 1000 }'; }
seccion() { echo "### $1" >> "$TMP/captura"; shift; [ $# -gt 0 ] && printf '%s\n' "$@" >> "$TMP/captura"; return 0; }

if [ "$SIMULAR" = 0 ]; then
  [ -f "$DOJO/camara/camara.py" ] || { echo "✗ no está la estación 3 en $DOJO/camara/"; exit 1; }
  if pgrep -f "camara.py|gst-launch-1.0" > /dev/null; then echo "✗ la cámara la usa otro proceso (ps aux | grep -E 'camara.py|gst-launch')"; exit 1; fi
  if [ "$(id -u)" != 0 ]; then sudo -v || { echo "✗ sudo es necesario (nvpmodel, jetson_clocks, el ventilador)"; exit 1; }; fi
fi
: > "$TMP/cambios"; : > "$TMP/captura"
CPID=""; RPID=""; VIVO=""; ABORTADA="no"; ETAPA="antes"; INICIO_CAM=""; TMAX=0
if [ "$SIMULAR" = 0 ] && [ "$(id -u)" != 0 ]; then
  ( while true; do sudo -n -v 2> /dev/null; sleep 60; done ) & VIVO=$!
fi

# 1 · cómo estaba (para regresarlo igual)
nvp() { if command -v nvpmodel > /dev/null; then nvpmodel -q 2>&1 | tr '\n' ' ' | sed 's/ *$//'; else echo "(sin nvpmodel: no es una Jetson)"; fi; }
NVP_ANTES="$(nvp)"
PWM_ANTES="$(leer_sys "$FAN/target_pwm")"
TC_ANTES="$(leer_sys "$FAN/temp_control")"
DMESG_N="$( (raiz dmesg 2> /dev/null || true) | wc -l | tr -d ' ')"
: > "$TMP/cambios"            # el dmesg de arriba solo cuenta líneas: no es un cambio
seccion antes "nvpmodel $NVP_ANTES" "fan_target_pwm $PWM_ANTES" "fan_temp_control $TC_ANTES" "dmesg_lineas $DMESG_N"
seccion config "etiqueta $ETQ" "modo $MODO" "ventilador $VEN" "clocks $([ "$CLOCKS" = 1 ] && echo si || echo no)" "minutos $MIN" "segundos $SEG" \
  "pre $PRE" "engine_sha256 $ENG_SHA" "temp_abortar $TEMP_ABORTAR" "temp_inicio_max $TEMP_INICIO_MAX" "reposo_s $REPOSO_S" \
  "simulado $([ "$SIMULAR" = 1 ] && echo si || echo no)"

restaurar() {
  local rc=$?
  trap - EXIT INT TERM
  trap '' HUP      # si la conexión ya se cortó, que otro SIGHUP no interrumpa el regreso
  local mal=0
  [ -n "$CPID" ] && kill -0 "$CPID" 2> /dev/null && { kill -INT "$CPID"; sleep 3; kill -9 "$CPID" 2> /dev/null; }
  [ -n "$RPID" ] && kill -0 "$RPID" 2> /dev/null && { kill -TERM "$RPID"; wait "$RPID" 2> /dev/null; }
  echo "== restaurando: modo 0, jetson_clocks --restore, el ventilador como estaba"
  if [ "$CLOCKS" = 1 ] && { [ -f "$CLOCKS_CONF" ] || [ "$SIMULAR" = 1 ]; }; then raiz jetson_clocks --restore "$CLOCKS_CONF" || mal=1; fi
  raiz nvpmodel -m 0 > /dev/null || mal=1
  if [ "$PWM_ANTES" != "no existe" ]; then escribir "$PWM_ANTES" "$FAN/target_pwm" || mal=1; fi
  if [ "$TC_ANTES" != "no existe" ]; then escribir "$TC_ANTES" "$FAN/temp_control" || mal=1; fi   # 1 = automático otra vez (≈ 51 °C lo prende)
  if [ "$mal" = 1 ]; then
    # Lo normal: la conexión se cortó y sudo ya no tiene la terminal donde se dio la contraseña. La cámara ya se detuvo (eso
    # no pide sudo), así que la Jetson no se calienta; el modo y el ventilador se regresan a mano en cuanto vuelvas a entrar.
    echo "✗ no pude regresar todo (¿sudo pidió contraseña?). En cuanto puedas, en la Jetson: sudo nvpmodel -m 0; echo 1 | sudo tee $FAN/temp_control"
  fi
  [ -n "$VIVO" ] && kill "$VIVO" 2> /dev/null
  seccion vigilancia "temp_max_vista $(grados "$TMAX")" "abortada $ABORTADA" "etapa $ETAPA" "restaurado $([ "$mal" = 0 ] && echo si || echo 'NO: sudo nvpmodel -m 0 y temp_control 1 a mano')"
  if [ "$SIMULAR" = 0 ]; then
    seccion alarmas
    (raiz dmesg 2> /dev/null || true) | tail -n +"$((DMESG_N + 1))" | grep -iE "soctherm|throttl|OC ALARM|over.?current|under.?voltage|refresh" >> "$TMP/captura" \
      || echo "(ninguna)" >> "$TMP/captura"
  else
    seccion alarmas "(simulado)"
  fi
  if [ -f "$REG.csv" ]; then
    cp "$REG.csv" "$AQUI/capturas/sostenido-$ETQ.csv"
    seccion registro "csv sostenido-$ETQ.csv" "filas $(grep -c '^[0-9]' "$REG.csv")" "$(grep -m1 '^# inicio_epoch' "$REG.csv" | sed 's/^# //')"
  else
    seccion registro "(sin registro)"
  fi
  seccion despues "nvpmodel $(nvp)" "fan_target_pwm $(leer_sys "$FAN/target_pwm")" \
    "fan_temp_control $(leer_sys "$FAN/temp_control")"
  seccion cambios
  cat "$TMP/cambios" >> "$TMP/captura"
  seccion fin
  { echo "# sostenido | sostenido.sh v1 | $ETQ | modo $MODO | ventilador $VEN | clocks $([ "$CLOCKS" = 1 ] && echo si || echo no) | $MIN min | $(date -Iseconds) | host $(hostname)"
    echo; cat "$TMP/captura"; } > "$CAPT"
  rm -rf "$TMP"
  echo "$([ "$ABORTADA" = no ] && echo ✓ || echo ✗) $CAPT$([ -f "$AQUI/capturas/sostenido-$ETQ.csv" ] && echo " y sostenido-$ETQ.csv") · abortada: $ABORTADA"
  # Abortada por temperatura: código 3, para que un «&&» no siga con la siguiente corrida sobre una Jetson caliente.
  [ "$rc" = 0 ] && [ "$ABORTADA" != no ] && rc=3
  exit "$rc"
}
trap restaurar EXIT
trap 'ABORTADA="Ctrl+C o kill (etapa $ETAPA)"; exit 130' INT TERM
# SIGHUP: se cortó el SSH (la red, la Mac se durmió). Sin esto, bash moriría a media corrida con la cámara corriendo, el modo
# cambiado y el ventilador quizá parado; así primero detiene la cámara (camara.py va en su propio grupo, no recibe el SIGHUP).
trap 'ABORTADA="se cortó la conexión (SIGHUP, etapa $ETAPA)"; exit 129' HUP

# 2 · enfriar, con el ventilador al máximo
ETAPA="enfriar"
# --store pregunta «Can I overwrite it? Y/N» si el archivo ya existe (y en un script se quedaría esperando): se borra antes.
if [ "$CLOCKS" = 1 ]; then raiz rm -f "$CLOCKS_CONF"; raiz jetson_clocks --store "$CLOCKS_CONF"; fi
if [ "$PWM_ANTES" != "no existe" ]; then
  [ "$TC_ANTES" != "no existe" ] && escribir 0 "$FAN/temp_control"   # manual: con temp_control=1 el kernel lo cambia solo
  escribir 255 "$FAN/target_pwm"
fi
ESPERO=0; T="$(temp_max)"
while [ "$SIMULAR" = 0 ] && [ "$T" -ge $((TEMP_INICIO_MAX * 1000)) ] && [ "$ESPERO" -lt "$ENFRIAR_S" ] && [ "$ESPERAR" = 1 ]; do
  echo "  enfriando: $(grados "$T") °C (espero a < $TEMP_INICIO_MAX °C)"; sleep 10; ESPERO=$((ESPERO + 10)); T="$(temp_max)"
done
seccion enfriar "espero_s $ESPERO" "temp_al_empezar $(grados "$T")" "esperar $([ "$ESPERAR" = 1 ] && echo si || echo 'no (--sin-esperar)')"
if [ "$SIMULAR" = 0 ] && [ "$ESPERAR" = 1 ] && [ "$T" -ge $((TEMP_INICIO_MAX * 1000)) ]; then
  ABORTADA="no se enfrió: $(grados "$T") °C después de $ESPERO s (TEMP_INICIO_MAX=$TEMP_INICIO_MAX)"; exit 1
fi

# 3 · el modo, los relojes y el ventilador de esta corrida
ETAPA="configurar"
raiz nvpmodel -m "$MODO"
[ "$CLOCKS" = 1 ] && raiz jetson_clocks       # frecuencias fijas al máximo del modo (desde L4T 32.4 ya no toca el ventilador sin --fan)
if [ "$PWM_ANTES" != "no existe" ]; then
  [ "$TC_ANTES" != "no existe" ] && escribir 0 "$FAN/temp_control"   # control manual: que el kernel no lo cambie solo
  escribir "$([ "$VEN" = si ] && echo 255 || echo 0)" "$FAN/target_pwm"
elif [ "$VEN" = no ]; then
  echo "  (no hay $FAN/target_pwm: si tu ventilador va directo a 5 V, desconéctalo con la Jetson apagada para «sin ventilador»)"
fi
[ "$VEN" = no ] && echo "  mira el ventilador: si sigue girando (algunos van a 5 V fijos), desconéctalo con la Jetson APAGADA y repite"

if [ "$SIMULAR" = 1 ]; then
  echo "+ python3 $AQUI/registrar.py --salida $REG --etiqueta sostenido-$ETQ &"
  echo "+ sleep $REPOSO_S   # reposo"
  echo "+ $CAMCMD --fuente camara --pre $PRE --orden Milk --segundos $SEG --salida $CAM &"
  echo "+ cada 5 s: si la temperatura llega a $TEMP_ABORTAR °C → kill -INT a camara.py"
  seccion reposo "(simulado)"; seccion camara "(simulado)"; seccion por-segundo "(simulado)"
  ETAPA="fin"; exit 0
fi

# 4 · registrar, reposo y la cámara
ETAPA="reposo"
python3 "$AQUI/registrar.py" --salida "$REG" --etiqueta "sostenido-$ETQ" --segundos 0 $([ "$SIMULAR" = 0 ] && echo --sudo) 2> "$TMP/registrar.err" & RPID=$!
sleep "$REPOSO_S"
T="$(temp_max)"; TMAX="$T"
seccion reposo "temp_inicio $(grados "$T")"
ETAPA="camara"
$CAMCMD --fuente camara --pre "$PRE" --orden Milk --segundos "$SEG" --salida "$CAM" > /dev/null 2> "$TMP/camara.err" & CPID=$!
for _ in $(seq 1 240); do   # ≤ 2 min a que dé su primer cuadro (camara.py lo avisa: «  1 cuadros · 0 s …»)
  if grep -q "^ *1 cuadros" "$TMP/camara.err" 2> /dev/null; then INICIO_CAM="$(date +%s.%N)"; break; fi
  kill -0 "$CPID" 2> /dev/null || break
  sleep 0.5
done
[ -n "$INICIO_CAM" ] || { ABORTADA="camara.py no dio su primer cuadro: $(tail -3 "$TMP/camara.err" | tr '\n' ' ')"; exit 1; }
echo "  cámara corriendo ($SEG s, modo $MODO, ventilador $VEN$([ "$CLOCKS" = 1 ] && echo ', jetson_clocks')); Ctrl+C la detiene y restaura"

# 5 · vigilar la temperatura
while kill -0 "$CPID" 2> /dev/null; do
  T="$(temp_max)"; [ "$T" -gt "$TMAX" ] && TMAX="$T"
  if [ "$T" -ge $((TEMP_ABORTAR * 1000)) ]; then
    ABORTADA="temperatura $(grados "$T") °C ≥ TEMP_ABORTAR=$TEMP_ABORTAR a los $(awk -v a="$INICIO_CAM" -v b="$(date +%s.%N)" 'BEGIN { printf "%.0f", b - a }') s"
    echo "✗ $ABORTADA: detengo la cámara"
    kill -INT "$CPID"
    break
  fi
  sleep 5
done
wait "$CPID" 2> /dev/null; CPID=""
kill -TERM "$RPID" 2> /dev/null; wait "$RPID" 2> /dev/null; RPID=""
seccion camara "inicio_epoch $INICIO_CAM"
if [ -f "$CAM" ]; then
  sed -n '/^### resumen/,/^### fin/p' "$CAM" | sed '1d;$d' >> "$TMP/captura"
  seccion por-segundo
  python3 "$AQUI/por_segundo.py" "$CAM" >> "$TMP/captura"
else
  echo "(camara.py no dejó su captura: $(tail -2 "$TMP/camara.err" | tr '\n' ' '))" >> "$TMP/captura"
  seccion por-segundo
fi
ETAPA="fin"
