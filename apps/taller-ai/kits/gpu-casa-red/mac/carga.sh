#!/usr/bin/env bash
# shellcheck disable=SC2029  # $HOST y lo demás se expanden en tu Mac a propósito
# La carga del aula de la estación 8, desde tu Mac, de punta a punta (≈ 4 a 6 min). Dado: no se toca.
#   caffeinate -i bash mac/carga.sh
# Tres tandas con las 48 preguntas del aula (mundo/aula.py), cada persona con POR_PERSONA preguntas seguidas:
# Antes de «directo» y antes de «red», esa misma tanda una vez sin anotar (--calentar): el motor en frío tarda más, y así
# las dos tandas que se comparan empiezan igual de calientes. Aun así, la primera ola (todas las personas llegan juntas)
# cambia de una tanda a otra: en dos ensayos de tu Mac salió en ≈ 110 y ≈ 320 ms por el túnel, y en ≈ 375 y ≈ 125 por el
# gateway. Con pocas preguntas, el p95 es esa ola: si lo que suma la red sale chico o negativo, es ruido; corre carga.sh
# otra vez y mira si el signo se sostiene.
#   1. directo: por el túnel de SSH al motor (127.0.0.1:TUNEL_PUERTO de tu Mac → 127.0.0.1:8000 de la laptop), con las personas
#      que atiende el motor. Es la vara del mismo día: sin red de la casa ni gateway.
#   2. red: por la red de tu casa al gateway (IP de la laptop:4000) con la llave del aula, las mismas personas.
#   3. fila: igual que red, con el doble de personas: las que no caben esperan su turno en el motor (no deben recibir error).
# Lo que la red y el gateway le suman al TTFT es «red» menos «directo». El motor y los lugares salen de plan.json (paso 2).
# Deja entrada/carga.json (lo anterior se mueve a entrada/anteriores/). Después: python3 pipeline/informe.py
set -uo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
HOST="${LAPTOP:-laptop-dojo}"
cd "$KIT" || exit 1
leer() { grep -m1 "^$1=" caso.env | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
[ -f plan.json ] || { echo "✗ falta plan.json: python3 pipeline/plan.py"; exit 1; }
[ -f secretos/aula.llave ] || { echo "✗ falta secretos/aula.llave: bash mac/traer.sh llaves"; exit 1; }
read -r CONFIG N < <(python3 -c "import json; p = json.load(open('plan.json'))['plan']; print(p['config'], p['a_la_vez'])") || exit 1
if [ -n "${LAPTOP_IP:-}" ]; then IP="$LAPTOP_IP"; else IP="$(ssh -G "$HOST" | awk '/^hostname /{print $2}')"; fi
T="$(leer TUNEL_PUERTO)"
G="http://$IP:$(leer GATEWAY_PUERTO)/v1"
if lsof -nP -iTCP:"$T" -sTCP:LISTEN >/dev/null 2>&1; then echo "✗ el puerto $T de tu Mac ya está ocupado (¿un túnel viejo?)"; exit 1; fi
if [ -f entrada/carga.json ]; then
  mkdir -p entrada/anteriores && mv entrada/carga.json "entrada/anteriores/carga.json.$(date +%Y%m%d-%H%M%S)"
fi

echo "== 1) directo: el túnel 127.0.0.1:$T → la laptop, $N a la vez con $CONFIG"
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -L "$T:127.0.0.1:$(leer MOTOR_PUERTO)" "$HOST" &
TUNEL=$!
trap 'kill $TUNEL 2>/dev/null' EXIT
for _ in $(seq 1 15); do curl -sf --max-time 2 "http://127.0.0.1:$T/v1/models" >/dev/null && break; sleep 1; done
QUIEN="$(curl -s --max-time 5 "http://127.0.0.1:$T/v1/models" | python3 -c "import json,sys; print(json.load(sys.stdin)['data'][0]['id'])" 2>/dev/null)"
[ "$QUIEN" = "$CONFIG" ] || { echo "✗ por el túnel contesta «${QUIEN:-nadie}», no «$CONFIG»: ¿está arriba la casa con este plan? (bash mac/traer.sh kit y casa.sh subir)"; exit 1; }
python3 mundo/aula.py --tanda directo --url "http://127.0.0.1:$T/v1" --modelo "$CONFIG" --personas "$N" --a-la-vez "$N" --config "$CONFIG" --calentar
python3 mundo/aula.py --tanda directo --url "http://127.0.0.1:$T/v1" --modelo "$CONFIG" --personas "$N" --a-la-vez "$N" --config "$CONFIG" --ip "$IP"
kill $TUNEL 2>/dev/null; wait $TUNEL 2>/dev/null; trap - EXIT

echo "== 2) red: $G con la llave del aula, $N a la vez"
python3 mundo/aula.py --tanda red --url "$G" --modelo "$(leer MODELO_AULA)" --llave secretos/aula.llave --personas "$N" --a-la-vez "$N" --config "$CONFIG" --calentar
python3 mundo/aula.py --tanda red --url "$G" --modelo "$(leer MODELO_AULA)" --llave secretos/aula.llave --personas "$N" --a-la-vez "$N" --config "$CONFIG" --ip "$IP"
echo "== 3) fila: lo mismo con $(( N * 2 )) a la vez (la mitad espera su turno)"
python3 mundo/aula.py --tanda fila --url "$G" --modelo "$(leer MODELO_AULA)" --llave secretos/aula.llave --personas $(( N * 2 )) --a-la-vez "$N" --config "$CONFIG" --ip "$IP"
echo "→ entrada/carga.json. Ahora: python3 pipeline/informe.py"
