#!/usr/bin/env bash
# Corre el Guiado de la estación 7 de IA Privada en una carpeta limpia, como lo haría una persona, con los archivos de
# esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar. Incluye los comandos de los precálculos «En el dojo» (secciones «pc …»).
# Uso: bash probar.sh <carpeta-vacía>    (≈ 25 min; crea su .venv con python3 e instala requirements.txt)
# Con DOJO_MODELOS=/otra/copia/modelo enlaza chat-chico de ahí en vez de bajarlo (805 MB).
# Necesita llama-server 1.1.0+, Docker Desktop abierto y libres los puertos 4000, 5436, 8104, 8201–8203 y 9972–9976.
# Lo que solo pasa en una GPU (paso 7) no se corre aquí: queda pendiente en la página.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../ia-privada-observabilidad"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python ".taller/py-${n// /-}.py"; }
espera() { python - "$@" <<'EOF2'
import sys, time; sys.path.insert(0, ".")
from mundo.comun import prom
q, seg = sys.argv[1], float(sys.argv[2])
t0 = time.time()
while time.time() - t0 < seg:
    try:
        if prom(q):
            break
    except OSError:
        pass
    time.sleep(3)
EOF2
}
M=sk-dojo-obs-maestra-5e2b8c           # la maestra (gateway.env)
MK=dojo-motor-obs-2d71                 # la clave de los motores (motores.env)

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude modelo --exclude resultados --exclude .respaldo --exclude .venv \
  --exclude .docker --exclude secretos -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller
export DOCKER_CONFIG="$D/.docker"
python3 - <<'EOF2'
import sys; sys.path.insert(0, "."); from mundo.comun import docker_env, compose; docker_env(); compose("down", "-v", timeout=300)
EOF2

# paso 0 · el mundo
paso "p0 venv" sh -c 'python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt 2>&1 | grep -v "^\[notice\]"; .venv/bin/python --version; llama-server --version 2>&1 | grep -E "^version"; docker version --format "Docker {{.Server.Version}}"'
source .venv/bin/activate
paso "p0 pip" sh -c 'pip show litellm prisma prometheus_client | grep -E "^(Name|Version)"'
paso "p0 modelos" python mundo/modelos.py
paso "p0 preparar" python mundo/preparar.py
paso "p0 arrancar" python mundo/despacho.py arrancar
paso "p0 imagenes" sh -c 'docker compose -p dojo-observabilidad images --format "{{.Repository}}:{{.Tag}} {{.Size}}" 2>/dev/null || docker compose -p dojo-observabilidad images'
paso "p0 claves" python mundo/claves.py --listar
paso "p0 buzon" python mundo/buzon.py leer
paso "p0 verificar" python verificar.py mundo
paso "p0 esqueleto" python verificar.py gateway scrape reglas avisos sonda

# precálculos en el dojo, con el mundo recién arrancado
py "pc kv" <<'EOF2'
# El KV cache de cada réplica (vllm:cache_config_info) contra lo que piden 8 conversaciones típicas del despacho.
import sys; sys.path.insert(0, ".")
from mundo.comun import REPLICAS, info_cache
for n, p in REPLICAS.items():
    i = info_cache(p)
    t = int(i["num_gpu_blocks"]) * int(i["block_size"])
    print(f"{n}: {int(i['num_gpu_blocks']):,} bloques × {i['block_size']} = {t:,} tokens · 8 × 6,500 = 52,000 → {t / 52000:.2f}× (vLLM del dojo, simulado)")
EOF2

# paso 1 · gateway.yaml: las métricas del gateway
usa gateway.yaml
paso "p1 arrancar" python mundo/gateway.py arrancar
paso "p1 sin llave" sh -c 'curl -s -o /dev/null -w "GET /metrics sin llave: HTTP %{http_code}\n" http://127.0.0.1:4000/metrics/; curl -s -o /dev/null -w "GET /metrics con la llave de Prometheus: HTTP %{http_code} → %{redirect_url}\n" -H "Authorization: Bearer $(cat observabilidad/secretos/prometheus.llave)" http://127.0.0.1:4000/metrics'
paso "p1 llave prometheus" sh -c 'K=$(cat observabilidad/secretos/prometheus.llave); curl -s -o /dev/null -w "/metrics/ con la llave de Prometheus: HTTP %{http_code}\n" -H "Authorization: Bearer $K" http://127.0.0.1:4000/metrics/; curl -s -o /dev/null -w "chat-chico con la llave de Prometheus: HTTP %{http_code}\n" -H "Authorization: Bearer $K" -H "Content-Type: application/json" -d "{\"model\":\"chat-chico\",\"messages\":[{\"role\":\"user\",\"content\":\"hola\"}],\"max_tokens\":4}" http://127.0.0.1:4000/v1/chat/completions; curl -s -o /dev/null -w "crear una clave con la llave de Prometheus: HTTP %{http_code}\n" -H "Authorization: Bearer $K" -H "Content-Type: application/json" -d "{}" http://127.0.0.1:4000/key/generate'
py "p1 virtual comun" <<'EOF2'
# Una clave virtual común (la de Open WebUI) tampoco puede leer /metrics: en la 1.111.0 pide un rol de administración.
import sys; sys.path.insert(0, ".")
from mundo.comun import claves, http
st, txt, _ = http("http://127.0.0.1:4000/metrics/", clave=claves()["open-webui"])
print(f"/metrics/ con la clave de Open WebUI: HTTP {st} · {txt[:150]}…")
EOF2
py "p1 etiquetas" <<'EOF2'
# 4 personas distintas preguntan por el gateway (campo user); ¿cuántas series de LiteLLM llevan su nombre?
import sys; sys.path.insert(0, ".")
from mundo.comun import claves, http
k = claves()
for p in ("ana", "beto", "carla", "dora"):
    st, _, _ = http("http://127.0.0.1:4000/v1/chat/completions", {"model": "chat-chico", "user": f"persona-{p}", "max_tokens": 4,
                    "messages": [{"role": "user", "content": "hola"}]}, k["open-webui"], timeout=60)
_, txt, _ = http("http://127.0.0.1:4000/metrics/", clave=k["prometheus"])
lineas = [l for l in txt.splitlines() if l.startswith("litellm_")]
print(f"series litellm_: {len(lineas)} · con «persona-» en sus etiquetas: {sum('persona-' in l for l in lineas)}")
ej = next(l for l in lineas if l.startswith("litellm_request_total_latency_metric_count"))
print(ej[:220])
EOF2
paso "p1 verificar" python verificar.py gateway

# paso 2 · prometheus.yml: qué lee
usa observabilidad/prometheus.yml
paso "p2 config" python mundo/promtool.py config
paso "p2 recargar" python mundo/recargar.py prometheus
espera 'count(up{job="sonda-despacho"} == 1) > 0' 90
py "p2 targets" <<'EOF2'
# Lo que Prometheus ve: cada target, su job y si contesta.
import sys; sys.path.insert(0, ".")
from mundo.comun import objetivos
for t in sorted(objetivos(), key=lambda t: (t["labels"]["job"], t["labels"].get("replica", ""))):
    print(f"{t['labels']['job']:<15} {t['labels'].get('replica', ''):<3} {t['scrapeUrl'][:62]:<62} {t['health']}")
EOF2
paso "p2 llama metrics" sh -c 'curl -s -o /dev/null -w "llama-server /metrics sin llave: HTTP %{http_code}\n" http://127.0.0.1:8104/metrics; curl -s -o /dev/null -w "vLLM (r1) /metrics sin llave: HTTP %{http_code}\n" http://127.0.0.1:8201/metrics; curl -s -H "Authorization: Bearer '"$MK"'" http://127.0.0.1:8104/metrics | grep -E "^llamacpp:(prompt_tokens_total|tokens_predicted_total|requests_processing|requests_deferred|predicted_tokens_seconds) "'
paso "p2 vllm metrics" sh -c 'curl -s http://127.0.0.1:8201/metrics | grep -E "^vllm:(num_requests_running|num_requests_waiting|kv_cache_usage_perc|num_preemptions_total)\{" ; curl -s http://127.0.0.1:8201/metrics | grep -E "^vllm:time_to_first_token_seconds_bucket" | grep -oE "le=\"[^\"]+\"" | tr "\n" " "; echo'
py "p2 series" <<'EOF2'
# Cuántas series guarda Prometheus por job (lo que crece el disco).
import sys; sys.path.insert(0, ".")
from mundo.comun import prom
total = 0
for r in sorted(prom('count by (job) ({job=~".+"})'), key=lambda r: -float(r["value"][1])):
    n = int(float(r["value"][1])); total += n
    print(f"{r['metric']['job']:<15} {n:>5}")
print(f"{'total':<15} {total:>5}")
EOF2
paso "p2 verificar" python verificar.py scrape

# paso 3 · reglas.yml: las alertas
usa observabilidad/reglas.yml
paso "p3 revisar" python mundo/promtool.py revisar
paso "p3 recargar" python mundo/recargar.py prometheus
sleep 20
py "p3 up" <<'EOF2'
# Las tres réplicas vivas: lo que da cada forma de contarlas.
import sys; sys.path.insert(0, ".")
from mundo.comun import prom
for q in ('up{job="vllm-chat"}', 'sum(up{job="vllm-chat"})', 'count(up{job="vllm-chat"} == 1)', 'absent(up{job="vllm-chat"})'):
    r = prom(q)
    print(f"{q:<36} → " + (", ".join(f"{x['metric'].get('replica', '')} {x['value'][1]}".strip() for x in r) if r else "(vacío)"))
EOF2
py "p3 reglas" <<'EOF2'
# Las reglas que cargó Prometheus y su estado ahora mismo.
import sys; sys.path.insert(0, ".")
from mundo.comun import reglas_cargadas
for r in reglas_cargadas():
    print(f"{r['name']:<19} {r['labels'].get('nivel', ''):<7} {r['state']}")
EOF2
paso "p3 verificar" python verificar.py reglas ocultas

# paso 4 · pruebas.yml: promtool test rules
usa observabilidad/pruebas.yml
paso "p4 prueba" python mundo/promtool.py prueba
py "p4 count" <<'EOF2'
# La misma prueba de las tres réplicas caídas, contra dos versiones «simplificadas» de ReplicaCaida (en una copia).
import shutil, subprocess, sys, tempfile; sys.path.insert(0, ".")
from pathlib import Path
from mundo.comun import IMAGENES, docker
for expr in ('count(up{job="vllm-chat"} == 1) < 3', 'absent(up{job="vllm-chat"})'):
    d = Path(tempfile.mkdtemp(dir=".taller"))
    shutil.copy("observabilidad/pruebas.yml", d)
    (d / "reglas.yml").write_text(Path("observabilidad/reglas.yml").read_text().replace('sum(up{job="vllm-chat"}) < 3', expr, 1))
    r = docker("run", "--rm", "--entrypoint", "promtool", "-v", f"{d.resolve()}:/o:ro", "-w", "/o", IMAGENES["prometheus"], "test", "rules", "pruebas.yml")
    malas = sorted({l.split("time: ")[1].split(",")[0] for l in r.stdout.splitlines() if "alertname: ReplicaCaida" in l})
    print(f"{expr:<36} → {'SUCCESS' if r.returncode == 0 else 'FAILED'}" + (f": ReplicaCaida no avisa en {', '.join(malas)}" if malas else ""))
    shutil.rmtree(d)
EOF2
paso "p4 verificar" python verificar.py pruebas

# paso 5 · alertmanager.yml y blackbox.yml: los avisos y la pregunta de prueba
usa observabilidad/alertmanager.yml
usa observabilidad/blackbox.yml
paso "p5 recargar" python mundo/recargar.py alertmanager blackbox
paso "p5 servicio" sh -c 'curl -s -X POST http://127.0.0.1:9976/preguntar -H "Authorization: Bearer $(cat observabilidad/secretos/sonda.llave)" -H "X-Persona: sonda" -H "Content-Type: application/json" -d "{\"pregunta\": \"¿Cuál es el código de verificación del documento PRUEBA-0001?\", \"modelo\": \"chat-chico\", \"max_tokens\": 32, \"temperature\": 0}"; echo; curl -s -X POST http://127.0.0.1:9976/preguntar -H "Authorization: Bearer $(python -c "import json; print(json.load(open(\".taller/claves.json\"))[\"open-webui\"])")" -H "X-Persona: abogada-01" -H "Content-Type: application/json" -d "{\"pregunta\": \"¿Cuál es el código de verificación del documento PRUEBA-0001?\", \"modelo\": \"chat-chico\", \"max_tokens\": 32, \"temperature\": 0}"; echo'
paso "p5 probe" sh -c 'curl -s "http://127.0.0.1:9974/probe?module=pregunta_prueba&target=http://host.docker.internal:9976/preguntar" | grep -E "^probe_(success|http_status_code|duration_seconds|failed_due_to_regex) "; echo "--- contra /eco (un 200 sin GIRASOL-7):"; curl -s "http://127.0.0.1:9974/probe?module=pregunta_prueba&target=http://host.docker.internal:9976/eco" | grep -E "^probe_(success|http_status_code|failed_due_to_regex) "'
sleep 150
paso "p5 buzon" python mundo/buzon.py leer 8
paso "p5 verificar" python verificar.py avisos latido sonda

# paso 6 · el simulacro
usa pipeline/simulacro.py
sleep 240   # que la sonda llene su ventana de 5 min antes de tirar piezas
paso "p6 simulacro" python pipeline/simulacro.py
paso "p6 resultados" python -m json.tool resultados/simulacro.json
paso "p6 buzon" python mundo/buzon.py leer 16
paso "p6 verificar" python verificar.py simulacro motores

# paso 7 · la GPU: lo que se puede en la Mac
usa pipeline/elegir.py
usa gpu.env
paso "p7 2060" python pipeline/elegir.py --muestra rtx-2060
paso "p7 l40s" python pipeline/elegir.py --muestra l40s
paso "p7 1080" python pipeline/elegir.py --muestra gtx-1080
paso "p7 todas" sh -c 'for m in rtx-3060 t4 rtx-4090; do python pipeline/elegir.py --muestra $m | sed -n "1p;/✓/p"; done'
paso "p7 tunel" python mundo/gpu.py tunel
paso "p7 plan" python mundo/gpu.py plan
paso "p7 receta" python mundo/gpu.py receta
paso "p7 verificar" python verificar.py elegir gpu

# todo
paso "final verificar" python verificar.py
paso "final estado" python mundo/despacho.py estado
