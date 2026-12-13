#!/usr/bin/env bash
# El ensayo en tu Mac (estación 8 de «Tu GPU en casa»): la casa ENTERA en chico, sin GPU NVIDIA. Lo mismo que corre en la laptop
# (casa/compose.yaml: el gateway LiteLLM, su Postgres y el exportador de métricas, con las mismas publicaciones de puertos),
# más el Prometheus de mac/prometheus/, la sonda, la carga del aula y un simulacro de caída. Lo único distinto: el motor es
# llama-server de Homebrew en la GPU de tu Mac (4 lugares de 2,048), y un puente lo pone en la red de Docker con el alias «motor».
#   bash mac/ensayo.sh            # ≈ 6 min → corridas/mac-ensayo/ (captura.txt, sonda.json, carga.json, apagon-mac.txt, …)
# Prueba de verdad, en tu Mac: que lo publicado en 0.0.0.0 se alcanza por la IP de la red y lo publicado en 127.0.0.1 no; que
# el gateway pide llave (401) y la del aula no administra; que Prometheus lee con su llave y su token, y ve la caída (up = 0);
# y cuánto le suman el gateway y la red al TTFT (directo contra por el gateway, el mismo día, la misma máquina).
# Antes: Docker Desktop prendido, brew install llama.cpp y el GGUF en modelos/ (bash laptop/bajar.sh q4, o cópialo de la 7).
# No toca secretos/ (usa corridas/mac-ensayo/secretos/) ni deja nada corriendo: al final baja todo y borra sus volúmenes.
set -uo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KIT" || exit 1
leer() { grep -m1 "^$1=" caso.env | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
PUERTO=8601
SLOTS=4
CONFIG=mac-llama-4
SAL=corridas/mac-ensayo
command -v llama-server >/dev/null || { echo "✗ no hay llama-server: brew install llama.cpp"; exit 1; }
docker info >/dev/null 2>&1 || { echo "✗ Docker no contesta: abre Docker Desktop"; exit 1; }
M="modelos/$(leer GGUF_Q4)"
[ -f "$M" ] || { echo "✗ falta $M: bash laptop/bajar.sh q4 (≈ 2.5 GB)"; exit 1; }
IP="${IP:-$(ipconfig getifaddr en0 || ipconfig getifaddr en1)}"
[ -n "$IP" ] || { echo "✗ tu Mac no tiene IP en la red (en0/en1): conéctala al Wi-Fi"; exit 1; }
for p in "$PUERTO" "$(leer GATEWAY_PUERTO)" "$(leer METRICAS_PUERTO)" "$(leer PROMETHEUS_PUERTO)"; do
  if lsof -nP -iTCP:"$p" -sTCP:LISTEN >/dev/null 2>&1; then echo "✗ el puerto $p de tu Mac ya está ocupado: lsof -nP -iTCP:$p -sTCP:LISTEN"; exit 1; fi
done
rm -rf "$SAL"; mkdir -p "$SAL"
export DOJO_SECRETOS="$KIT/$SAL/secretos"
CASA=(docker compose -p dojo-casa-ensayo --env-file "$SAL/casa.env" -f casa/compose.yaml -f mac/ensayo-compose.yaml)
VIGILA=(docker compose -p dojo-vigilancia-ensayo -f mac/prometheus/compose.yaml)
CAP="$SAL/captura.txt"
seccion() { echo "### $1" >> "$CAP"; }

limpiar() {
  "${CASA[@]}" down -v >/dev/null 2>&1
  "${VIGILA[@]}" down -v >/dev/null 2>&1
  kill "${SERVIDOR:-0}" 2>/dev/null
  rm -f mac/prometheus/objetivos/gateway.json mac/prometheus/objetivos/laptop.json
}
trap limpiar EXIT

{ echo "# ensayo | ensayo.sh v1 | $(date -Iseconds) | tu-mac"; echo
  echo "### versiones"
  echo "docker=$(docker version --format '{{.Server.Version}}') compose=$(docker compose version --short)"
  echo "llama-server=$(llama-server --version 2>&1 | grep -m1 '^version' | cut -d' ' -f2-)"
  echo "litellm=$(leer LITELLM_IMAGEN) postgres=$(leer POSTGRES_IMAGEN) python=$(leer PYTHON_IMAGEN) prometheus=$(leer PROMETHEUS_IMAGEN)"
  echo "ip=$IP"; } > "$CAP"

echo "== 1) llama-server en tu Mac: SOLO en 127.0.0.1:$PUERTO ($SLOTS lugares de $(leer CTX_SLOT_APUESTA) tokens)"
llama-server -m "$M" --alias "$CONFIG" --host 127.0.0.1 --port $PUERTO -np $SLOTS -c $(( SLOTS * $(leer CTX_SLOT_APUESTA) )) -ngl 99 -fa on \
  --reasoning off --metrics > "$SAL/llama-server.log" 2>&1 &
SERVIDOR=$!
for _ in $(seq 1 120); do curl -sf --max-time 2 "http://127.0.0.1:$PUERTO/health" >/dev/null && break; sleep 0.5; done

echo "== 2) casa.env del ensayo (el de la laptop lo escribe pipeline/plan.py) y los secretos (en $SAL/secretos/)"
python3 - "$SAL/casa.env" "$CONFIG" "$SLOTS" <<'PY'
import sys; sys.path.insert(0, ".")
from mundo.comun import caso, ctx_slot
c = caso(); salida, config, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
v = {"COMPOSE_PROJECT_NAME": "dojo-casa-ensayo", "COMPOSE_PROFILES": "mac", "MOTOR_CONFIG": config, "LUGARES": n,
     "CTX_TOTAL": n * ctx_slot(n, c), "MOTOR_PUBLICA": f"127.0.0.1:{c['MOTOR_PUERTO']}", "GATEWAY_PUBLICA": f"0.0.0.0:{c['GATEWAY_PUERTO']}",
     "METRICAS_PUBLICA": f"0.0.0.0:{c['METRICAS_PUERTO']}"}
for k in ["LLAMA_IMAGEN", "VLLM_IMAGEN", "LITELLM_IMAGEN", "POSTGRES_IMAGEN", "PYTHON_IMAGEN", "GGUF_Q4", "REV_4B_AWQ", "CONTEXTO", "UTIL", "VLLM_DTYPE", "MODELO_AULA"]:
    v[k] = c[k]
open(salida, "w").write("# casa.env del ensayo en tu Mac (mac/ensayo.sh)\n" + "".join(f"{k}={x}\n" for k, x in v.items()))
PY
bash laptop/casa.sh secretos | sed 's/^/   /'
chmod o+r casa/gateway.yaml

echo "== 3) la casa en Docker: gateway (0.0.0.0:4000), Postgres (sin publicar), métricas (0.0.0.0:9400), y el puente «motor»"
T0=$(date +%s)
"${CASA[@]}" up -d 2>&1 | tail -n 3
for _ in $(seq 1 120); do curl -sf --max-time 2 "http://127.0.0.1:$(leer GATEWAY_PUERTO)/health/liveliness" >/dev/null && break; sleep 2; done
GW_S=$(( $(date +%s) - T0 ))
echo "   gateway listo en $GW_S s"
seccion compose; { echo "gateway_listo_s=$GW_S"; "${CASA[@]}" ps --format '{{.Service}} {{.State}} {{.Ports}}'; } >> "$CAP"

echo "== 4) las llaves (laptop/llaves.py, con la maestra del ensayo)"
DOJO_GATEWAY="http://127.0.0.1:$(leer GATEWAY_PUERTO)" python3 laptop/llaves.py | sed 's/^/   /'
seccion llaves; DOJO_GATEWAY="http://127.0.0.1:$(leer GATEWAY_PUERTO)" python3 laptop/llaves.py --listar | sed 's/sk-…[A-Za-z0-9_-]*/sk-…/' >> "$CAP"

echo "== 5) Prometheus en tu Mac (127.0.0.1:$(leer PROMETHEUS_PUERTO)) leyendo la casa por $IP"
echo "[{\"targets\": [\"$IP:$(leer GATEWAY_PUERTO)\"], \"labels\": {\"maquina\": \"ensayo\"}}]" > mac/prometheus/objetivos/gateway.json
echo "[{\"targets\": [\"$IP:$(leer METRICAS_PUERTO)\"], \"labels\": {\"maquina\": \"ensayo\"}}]" > mac/prometheus/objetivos/laptop.json
"${VIGILA[@]}" up -d 2>&1 | tail -n 1

echo "== 6) la sonda contra $IP (como cualquier equipo de tu casa)"
python3 mundo/sonda.py --ip "$IP" --salida "$SAL/sonda.json" | sed 's/^/   /'
seccion "solo-en-127"
for p in $PUERTO 5432; do
  if nc -z -G 2 "$IP" "$p" 2>/dev/null; then echo "$p abierto-en-la-red" ; else echo "$p cerrado-en-la-red"; fi
done | tee -a "$CAP" | sed 's/^/   /'

echo "== 7) la carga del aula: calentar y directo (127.0.0.1:$PUERTO), calentar y por el gateway ($IP:4000) con $SLOTS, y la fila con $(( SLOTS * 2 ))"
python3 mundo/aula.py --tanda directo --url "http://127.0.0.1:$PUERTO/v1" --modelo $CONFIG --personas $SLOTS --a-la-vez $SLOTS \
  --config $CONFIG --calentar | sed 's/^/   /'
python3 mundo/aula.py --tanda directo --url "http://127.0.0.1:$PUERTO/v1" --modelo $CONFIG --personas $SLOTS --a-la-vez $SLOTS \
  --config $CONFIG --ip "$IP" --salida "$SAL/carga.json" | sed 's/^/   /'
python3 mundo/aula.py --tanda red --url "http://$IP:$(leer GATEWAY_PUERTO)/v1" --modelo "$(leer MODELO_AULA)" --llave "$DOJO_SECRETOS/aula.llave" \
  --personas $SLOTS --a-la-vez $SLOTS --config $CONFIG --calentar | sed 's/^/   /'
python3 mundo/aula.py --tanda red --url "http://$IP:$(leer GATEWAY_PUERTO)/v1" --modelo "$(leer MODELO_AULA)" --llave "$DOJO_SECRETOS/aula.llave" \
  --personas $SLOTS --a-la-vez $SLOTS --config $CONFIG --ip "$IP" --salida "$SAL/carga.json" | sed 's/^/   /'
python3 mundo/aula.py --tanda fila --url "http://$IP:$(leer GATEWAY_PUERTO)/v1" --modelo "$(leer MODELO_AULA)" --llave "$DOJO_SECRETOS/aula.llave" \
  --personas $(( SLOTS * 2 )) --a-la-vez $SLOTS --config $CONFIG --ip "$IP" --salida "$SAL/carga.json" | sed 's/^/   /'

echo "== 7b) el nombre del modelo: el gateway le pide «motor»; llama-server, ¿revisa el nombre? (vLLM sí: por eso sirve dos)"
seccion modelo
{ echo "motor-con-otro-nombre status=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PUERTO/v1/chat/completions" \
    -H 'Content-Type: application/json' -d '{"model":"otro-nombre","messages":[{"role":"user","content":"hola"}],"max_tokens":1}')"
  python3 - "http://127.0.0.1:$(leer GATEWAY_PUERTO)" "$DOJO_SECRETOS/profe.llave" <<'PY'
import json, sys, urllib.request
url, llave = sys.argv[1], open(sys.argv[2]).read().strip()
r = urllib.request.Request(url + "/v1/chat/completions", json.dumps({"model": "aula", "messages": [{"role": "user", "content": "hola"}],
                           "max_tokens": 4}).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + llave})
d = json.load(urllib.request.urlopen(r, timeout=60))
print("gateway-responde model=" + str(d.get("model")))
PY
} | tee -a "$CAP" | sed 's/^/   /'

echo "== 8) lo que lee Prometheus (después de dos vueltas de lectura)"
sleep 35
seccion prometheus-up
curl -s "http://127.0.0.1:$(leer PROMETHEUS_PUERTO)/api/v1/query?query=up" | python3 -c "
import json, sys
for r in json.load(sys.stdin)['data']['result']:
    print(r['metric']['job'], r['metric']['instance'].split(':')[-1], 'up=' + r['value'][1])" | tee -a "$CAP" | sed 's/^/   /'
seccion prometheus-metricas
curl -s "http://127.0.0.1:$(leer PROMETHEUS_PUERTO)/api/v1/label/__name__/values" | python3 -c "
import json, sys
n = json.load(sys.stdin)['data']
for pre in ('litellm_', 'llamacpp:', 'dojo_'):
    xs = [x for x in n if x.startswith(pre)]
    print(pre, len(xs), ' '.join(sorted(xs)[:6]))" | tee -a "$CAP" | sed 's/^/   /'

echo "== 9) el simulacro de caída, sin desconectar nada: se paran el gateway y las métricas 45 s y se vuelven a arrancar"
python3 mundo/simulacro.py --ip "$IP" --salida "$SAL/apagon-mac.txt" \
  --cortar "docker compose -p dojo-casa-ensayo --env-file $SAL/casa.env -f casa/compose.yaml -f mac/ensayo-compose.yaml stop gateway metricas" \
  --prender "docker compose -p dojo-casa-ensayo --env-file $SAL/casa.env -f casa/compose.yaml -f mac/ensayo-compose.yaml start gateway metricas" \
  --reloj "python3 -c 'import time; print(time.time())'" --como-prende boton --a-mano no --sin-luz-s 45 | sed 's/^/   /'

seccion log-gateway
"${CASA[@]}" logs gateway 2>&1 | grep -E -i 'version|Uvicorn running|prisma|error' | cut -c1-240 | head -n 15 >> "$CAP"
echo "### fin" >> "$CAP"
rm -rf "$DOJO_SECRETOS"                          # las llaves del ensayo no se quedan (ni siquiera estas)
echo "→ $SAL/ (captura.txt, sonda.json, carga.json, apagon-mac.txt, llama-server.log). Todo abajo."
