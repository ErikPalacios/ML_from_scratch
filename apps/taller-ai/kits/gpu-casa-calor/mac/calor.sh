#!/usr/bin/env bash
# shellcheck disable=SC2029  # $REMOTO, $C y lo demás se expanden en tu Mac a propósito (nombres fijos, sin espacios)
# UNA corrida larga de la estación 7 de «Tu GPU en casa», desde tu Mac, de punta a punta:
#   caffeinate -i bash mac/calor.sh base "mesa, 24 °C"         # ≈ 27 min: 30 s de reposo, 20 min de carga, 5 de enfriar
#   caffeinate -i bash mac/calor.sh ventilada "levantada 3 cm, 24 °C"
#   caffeinate -i bash mac/calor.sh ajustada "levantada, 4 a la vez, 24 °C"
# El segundo argumento es tu nota: dónde estaba la laptop y la temperatura del cuarto. Va dentro del registro.
# Hace: 1) arranca en la laptop el motor que eligió la estación 6 (entrada/informe-a6.json; en «ajustada», con menos lugares);
# 2) arranca el registrador en la laptop (cada segundo: nvidia-smi.exe y el contador de tokens, con el reloj de WSL);
# 3) REPOSO_S de reposo; 4) abre el túnel 8700 → 8000, MARCA «carga» en la laptop y corre la carga sostenida del aula
# (mundo/sostenida.py) DURACION_MIN minutos; MARCA «fin-carga»; 5) para el motor; 6) ENFRIAR_MIN minutos más de registro;
# 7) para el registrador y trae todo a entrada/<corrida>/ (registro.txt, captura.txt y carga.json).
# Las marcas de fase las pone la LAPTOP (ssh … marcar): el mismo reloj que las lecturas. Lo viejo de entrada/<corrida>/ se
# mueve a entrada/anteriores/, nunca se borra. Pide la estación 2 (ssh laptop-dojo) y el kit copiado (el README).
set -uo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
C="${1:-}"
NOTA="${2:-sin nota}"
HOST="${LAPTOP:-laptop-dojo}"
REMOTO="dojo/calor"
PUERTO_MAC=8700
cd "$KIT" || exit 1
leer() { grep -m1 "^$1=" caso.env | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
case ",$(leer CORRIDAS)," in *",$C,"*) ;; *) echo "uso: bash $0 <$(leer CORRIDAS | tr , '|')> \"nota\""; exit 2 ;; esac
[ -f entrada/informe-a6.json ] || { echo "✗ falta entrada/informe-a6.json (el informe.json de la estación 6)"; exit 1; }
read -r CONFIG PERSONAS < <(python3 -c "
import json, sys; sys.path.insert(0, '.')
from mundo.comun import config_de
print(*config_de('$C', json.load(open('entrada/informe-a6.json'))))") || exit 1
if lsof -nP -iTCP:$PUERTO_MAC -sTCP:LISTEN >/dev/null 2>&1; then
  echo "✗ el puerto $PUERTO_MAC de tu Mac ya está ocupado (¿un túnel viejo?): lsof -nP -iTCP:$PUERTO_MAC -sTCP:LISTEN"; exit 1
fi
if [ -d "entrada/$C" ] && [ -n "$(ls -A "entrada/$C" 2>/dev/null)" ]; then
  VIEJO="entrada/anteriores/$C-$(date +%Y%m%d-%H%M%S)"
  mkdir -p entrada/anteriores && mv "entrada/$C" "$VIEJO" && echo "== lo anterior de $C quedó en $VIEJO"
fi
mkdir -p "entrada/$C"
marcar() { ssh "$HOST" "bash ~/$REMOTO/laptop/registrador.sh marcar $1"; }

echo "== 1) el motor en la laptop: $CONFIG ($PERSONAS a la vez) para la corrida $C"
ssh "$HOST" "bash ~/$REMOTO/laptop/motor.sh arrancar $CONFIG $C" || { echo "✗ el motor no arrancó: arriba dice por qué"; exit 1; }
echo "== 2) el registrador en la laptop (cada $(leer MUESTREO_S) s)"
ssh "$HOST" "bash ~/$REMOTO/laptop/registrador.sh empezar $C $CONFIG $PERSONAS '${NOTA//\'/}'" || { ssh "$HOST" "bash ~/$REMOTO/laptop/motor.sh parar"; exit 1; }
echo "== 3) $(leer REPOSO_S) s de reposo (la temperatura de partida)"
sleep "$(leer REPOSO_S)"
echo "== 4) el túnel 127.0.0.1:$PUERTO_MAC → la laptop, y $(leer DURACION_MIN) min de carga del aula"
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -L "$PUERTO_MAC:127.0.0.1:8000" "$HOST" &
TUNEL=$!
trap 'kill $TUNEL 2>/dev/null' EXIT
for _ in 1 2 3 4 5 6 7 8 9 10; do curl -sf --max-time 2 "http://127.0.0.1:$PUERTO_MAC/v1/models" >/dev/null && break; sleep 1; done
marcar carga
python3 mundo/sostenida.py --corrida "$C" --config "$CONFIG" --personas "$PERSONAS" --url "http://127.0.0.1:$PUERTO_MAC/v1"
CLIENTE=$?
marcar fin-carga
kill $TUNEL 2>/dev/null; wait $TUNEL 2>/dev/null; trap - EXIT
echo "== 5) parar el motor"
ssh "$HOST" "bash ~/$REMOTO/laptop/motor.sh parar"
echo "== 6) $(leer ENFRIAR_MIN) min de enfriar (el registrador sigue)"
sleep $(( $(leer ENFRIAR_MIN) * 60 ))
echo "== 7) parar el registrador y traer todo a entrada/$C/"
ssh "$HOST" "bash ~/$REMOTO/laptop/registrador.sh parar"
scp -q "$HOST:~/$REMOTO/registros/$C.txt" "entrada/$C/registro.txt"
scp -q "$HOST:~/$REMOTO/capturas/$C.txt" "entrada/$C/captura.txt"
[ $CLIENTE -eq 0 ] || echo "⚠ la carga terminó con código $CLIENTE: arriba está su error (el registro se trajo igual)"
echo "✓ entrada/$C/: $(cd "entrada/$C" && echo *) · sigue: python3 pipeline/curva.py"
