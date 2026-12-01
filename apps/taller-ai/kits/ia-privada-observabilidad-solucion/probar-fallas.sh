#!/usr/bin/env bash
# Las 6 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (con el despacho arriba y todo en verde):
# romper --mostrar --falla X, el síntoma con verificar.py, la confirmación, el arreglo (como lo haría la persona) y
# romper --verificar. Deja cada salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 35 min: la de Prometheus caído espera el «SIN LATIDO»)
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
D="$1"; LOG="$D-fallas.log"
: > "$LOG"
cd "$D"
source .venv/bin/activate
export DOCKER_CONFIG="$D/.docker"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { cp "$SOL/$1" "$1"; }
# como lo haría la persona: después de un arreglo, esperar a que lo reiniciado vuelva a reportar antes de verificar
sano() { python -c "import sys; sys.path.insert(0, '.'); import romper; sys.exit(0 if romper.esperar_sano(420) else 1)"; }

paso "antes" python verificar.py

# 1 · absent-up: la regla de réplica caída con absent()
paso "absent-up romper" python romper.py --mostrar --falla absent-up
paso "absent-up sintoma" python verificar.py reglas ocultas
paso "absent-up confirma" sh -c 'grep -n -A1 "alert: ReplicaCaida" observabilidad/reglas.yml; python - <<EOF
import sys; sys.path.insert(0, ".")
from mundo.comun import prom
for q in ("up{job=\"vllm-chat\"}", "absent(up{job=\"vllm-chat\"})"):
    r = prom(q); print(q, "→", [x["metric"].get("replica", "") + " " + x["value"][1] for x in r] or "(vacío)")
EOF'
usa observabilidad/reglas.yml
paso "absent-up arreglo" python mundo/recargar.py prometheus
sano
paso "absent-up verificar" python romper.py --verificar

# 2 · etiqueta-persona: el gasto por persona prendido en el gateway
paso "etiqueta-persona romper" python romper.py --mostrar --falla etiqueta-persona
paso "etiqueta-persona sintoma" python verificar.py gateway
paso "etiqueta-persona confirma" sh -c 'grep -nE "callbacks|enable_end_user|exclude" gateway.yaml; python - <<EOF
import sys; sys.path.insert(0, ".")
from mundo.comun import claves, http
k = claves()
_, antes, _ = http("http://127.0.0.1:4000/metrics/", clave=k["prometheus"])
for p in ("ana", "beto", "carla", "dora"):
    http("http://127.0.0.1:4000/v1/chat/completions", {"model": "chat-chico", "user": f"persona-{p}", "max_tokens": 4,
         "messages": [{"role": "user", "content": "hola"}]}, k["open-webui"], timeout=60)
_, txt, _ = http("http://127.0.0.1:4000/metrics/", clave=k["prometheus"])
n0, n1 = (sum(l.startswith("litellm_") for l in t.splitlines()) for t in (antes, txt))
con = sum("persona-" in l for l in txt.splitlines())
print(f"series litellm_: {n0} antes de las 4 personas → {n1} después · con «persona-»: {con}")
print(next(l for l in txt.splitlines() if "persona-ana" in l and l.startswith("litellm_request_total_latency_metric_count"))[:230])
EOF'
usa gateway.yaml
paso "etiqueta-persona arreglo" python mundo/gateway.py arrancar
sano
paso "etiqueta-persona verificar" python romper.py --verificar

# 3 · prometheus-caido: Prometheus parado; el silencio
paso "prometheus-caido romper" python romper.py --mostrar --falla prometheus-caido
paso "prometheus-caido sintoma" python verificar.py scrape latido
T0=$(date +%s)
python - <<'EOF2'
import sys, time; sys.path.insert(0, ".")
from mundo.comun import buzon
t0 = time.time()
while time.time() - t0 < 720 and not any(a["estado"] == "SIN LATIDO" and time.time() - __import__("datetime").datetime.fromisoformat(a["hora"]).timestamp() < 700 for a in buzon()["avisos"]):
    time.sleep(5)
EOF2
echo "### prometheus-caido espera" >> "$LOG"; echo "el «SIN LATIDO» llegó $(( $(date +%s) - T0 )) s después del síntoma" | tee -a "$LOG"; echo >> "$LOG"
paso "prometheus-caido confirma" sh -c 'python mundo/buzon.py leer 5; python verificar.py latido'
paso "prometheus-caido arreglo" sh -c 'docker compose -p dojo-observabilidad start prometheus; sleep 90; python mundo/buzon.py leer 2'
sano
paso "prometheus-caido verificar" python romper.py --verificar

# 4 · sonda-sin-documento: el índice sin PRUEBA-0001
paso "sonda-sin-documento romper" python romper.py --mostrar --falla sonda-sin-documento
paso "sonda-sin-documento sintoma" python verificar.py sonda
paso "sonda-sin-documento confirma" sh -c 'python mundo/servicio.py estado; curl -s -X POST http://127.0.0.1:9976/preguntar -H "Authorization: Bearer $(cat observabilidad/secretos/sonda.llave)" -H "X-Persona: sonda" -H "Content-Type: application/json" -d "{\"pregunta\": \"¿Cuál es el código de verificación del documento PRUEBA-0001?\", \"modelo\": \"chat-chico\", \"max_tokens\": 32, \"temperature\": 0}"; echo; python - <<EOF
import sys; sys.path.insert(0, ".")
from mundo.comun import prom
print("up de todo:", sorted({x["metric"]["job"] + "=" + x["value"][1] for x in prom("min by (job) (up)")}))
EOF'
paso "sonda-sin-documento arreglo" python mundo/servicio.py indexar
sleep 240   # que la ventana de 5 min de la sonda vuelva a 1 (romper --verificar pide todo en verde)
sano
paso "sonda-sin-documento verificar" python romper.py --verificar

# 5 · kv-recortado: la réplica 2 con menos memoria
paso "kv-recortado romper" python romper.py --mostrar --falla kv-recortado
paso "kv-recortado sintoma" python verificar.py motores
paso "kv-recortado confirma" sh -c 'grep -n "^MEMORIA" motores.env; python mundo/motores.py log r2 | grep -E "Available KV cache|GPU KV cache size|gpu_memory_utilization"'
paso "kv-recortado arreglo" sh -c 'sed -i "" "s/^MEMORIA_R2=.*/MEMORIA_R2=/" motores.env; python mundo/motores.py parar r2; python mundo/motores.py arrancar r2'
sano
paso "kv-recortado verificar" python romper.py --verificar

# 6 · scrape-puerto: Prometheus busca la réplica 3 en otro puerto
paso "scrape-puerto romper" python romper.py --mostrar --falla scrape-puerto
sleep 20
paso "scrape-puerto sintoma" python verificar.py scrape
paso "scrape-puerto confirma" sh -c 'grep -n "820\|823" observabilidad/prometheus.yml; curl -s -o /dev/null -w "r3 en tu Mac (127.0.0.1:8203/health): HTTP %{http_code}\n" http://127.0.0.1:8203/health'
usa observabilidad/prometheus.yml
paso "scrape-puerto arreglo" python mundo/recargar.py prometheus
sleep 20
sano
paso "scrape-puerto verificar" python romper.py --verificar

paso "despues" python verificar.py
