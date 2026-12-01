#!/usr/bin/env bash
# Corre el Guiado de la estación 6 de IA Privada en una carpeta limpia, como lo haría una persona, con los archivos de
# esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar. Incluye los comandos de los precálculos «En el dojo» (secciones «pc …»), con números del kit.
# Uso: bash probar.sh <carpeta-vacía>    (≈ 25 min; crea su .venv con python3 e instala requirements.txt)
# Con DOJO_MODELOS=/otra/copia/modelo enlaza los modelos de ahí en vez de bajarlos (≈ 5.2 GB).
# Necesita llama-server 1.1.0+, Docker Desktop abierto y libres los puertos 4000, 5434, 8101, 8104, 8105 y 9932.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../ia-privada-evals"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tr '\r' '\n' | grep -vE '^  [0-9]+/[0-9]+ G-[0-9]+$' | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
# un precálculo o una prueba en Python: el código llega por la entrada estándar, se guarda en .taller/ y se corre
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python ".taller/py-${n// /-}.py"; }
zona() { python mundo/red.py correr -- "$@"; }
M=sk-dojo-despacho-6a2f0c91d4          # la maestra (gateway.env, de la estación 5)
MK=dojo-motor-4e8a21                   # la clave de los motores (motores.env)

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude almacen --exclude modelo --exclude cache --exclude indices \
  --exclude resultados --exclude corridas --exclude .respaldo --exclude .venv -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller
docker rm -f dojo-despacho-pg >/dev/null 2>&1

# paso 0 · el despacho de la estación 5, ya armado, más el motor del juez y la corrida rag9
paso "p0 venv" sh -c 'python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt 2>&1 | grep -v "^\[notice\]"; .venv/bin/python --version; llama-server --version 2>&1 | grep -E "^version"'
source .venv/bin/activate
paso "p0 modelos" python mundo/modelos.py
paso "p0 listar" python mundo/modelos.py --listar
paso "p0 preparar" python mundo/preparar.py
paso "p0 crear" python mundo/crear.py
paso "p0 motores" python mundo/motores.py arrancar
py "p0 directo" <<'EOF'
# Los tres motores, preguntados directo (con la clave de los motores): qué sirven y con cuánto contexto.
import json, urllib.request
for n, p in (("grande", 8101), ("chico", 8104), ("juez", 8105)):
    d = json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{p}/props", headers={"Authorization": "Bearer dojo-motor-4e8a21"})))
    print(f"{n:<7} :{p} · {d['model_alias']} · {d['model_path'].split('/')[-1]} · n_ctx {d['default_generation_settings']['n_ctx']} · slots {d['total_slots']}")
EOF
paso "p0 pared" python mundo/red.py probar
paso "p0 gateway" python mundo/gateway.py arrancar
paso "p0 claves" python pipeline/claves.py
paso "p0 api" python mundo/api.py arrancar
paso "p0 rag9" sh -c 'cat corridas/VIGENTE; cat corridas/historial.jsonl; python -c "import json; m = json.load(open(\"corridas/rag9/manifiesto.json\")); print(m[\"llm\"], m[\"n\"], m[\"split\"]); print(json.load(open(\"corridas/rag9/juicio.json\"))); c = json.load(open(\"corridas/rag9/calibracion.json\")); print(\"su calibración: kappa\", round(c[\"kappa\"], 2), \"· falso pase\", c[\"falso_pase\"], \"de\", c[\"reprobadas\"], \"· juez\", c[\"juez\"][\"modelo\"], \"directo\")"'
paso "p0 verificar" python verificar.py mundo despacho
paso "p0 esqueleto" python verificar.py gateway clave juez calibracion guardas reglas examen

# paso 1 · el juez en el gateway, sin respaldo, con su clave de servicio
usa gateway.yaml
usa pipeline/clave_juez.py
paso "p1 arrancar" python mundo/gateway.py arrancar
paso "p1 model info" sh -c 'curl -s -H "Authorization: Bearer '"$M"'" http://127.0.0.1:4000/v1/model/info | python -c "import json, sys; [print(m[\"model_name\"], \"· id\", m[\"model_info\"][\"id\"], \"·\", m[\"model_info\"].get(\"archivo\", \"-\"), (m[\"model_info\"].get(\"sha256\") or \"-\")[:12]) for m in json.load(sys.stdin)[\"data\"]]"'
paso "p1 clave" python pipeline/clave_juez.py
paso "p1 otra vez" python pipeline/clave_juez.py
paso "p1 ver" python pipeline/clave_juez.py --ver
paso "p1 juez.env" sh -c 'sed -E "s/(sk-[A-Za-z0-9]{3})[A-Za-z0-9_-]+/\1…/" juez.env'
paso "p1 cruzadas" sh -c 'J=$(grep ^CLAVE juez.env | cut -d= -f2); R=$(grep ^CLAVE rag.env | cut -d= -f2); for par in "juez:chat-grande:$J" "rag:juez:$R" "juez:juez:$J"; do IFS=: read -r k mo c <<< "$par"; printf "clave «%s» pidiendo %-12s " "$k" "$mo"; curl -s -o /dev/null -w "HTTP %{http_code}\n" http://127.0.0.1:4000/v1/chat/completions -H "Authorization: Bearer $c" -H "Content-Type: application/json" -d "{\"model\": \"$mo\", \"messages\": [{\"role\": \"user\", \"content\": \"hola\"}], \"max_tokens\": 2}"; done'
paso "p1 cabeceras" sh -c 'J=$(grep ^CLAVE juez.env | cut -d= -f2); curl -s -D - -o /dev/null http://127.0.0.1:4000/v1/chat/completions -H "Authorization: Bearer $J" -H "Content-Type: application/json" -d "{\"model\": \"juez\", \"messages\": [{\"role\": \"user\", \"content\": \"Contesta {\\\"error\\\": false}\"}], \"max_tokens\": 8}" | grep -iE "^(HTTP|x-litellm-(model-id|model-group|attempted-retries|attempted-fallbacks|overhead-duration-ms))" | tr -d "\r"'
paso "p1 verificar" python verificar.py gateway clave

# paso 2 · el juez del despacho: identidad, un veredicto con prueba, calibrar y recalificar la base
usa pipeline/juez_despacho.py
paso "p2 identidad" zona python pipeline/juez_despacho.py identidad
paso "p2 directo" python pipeline/juez.py directo calibrar
paso "p2 calibrar" zona python pipeline/juez_despacho.py calibrar
paso "p2 otra vez" zona python pipeline/juez_despacho.py calibrar
py "p2 iguales" <<'EOF'
# ¿El mismo 4B califica igual directo al motor y por el gateway? Veredicto por veredicto, en las 68 calificaciones.
import json, hashlib, sys
sys.path[:0] = [".", "pipeline"]
import juez
from mundo.comun import leer_jsonl
d, g = json.load(open("corridas/calibracion-directo.json")), json.load(open("corridas/calibracion.json"))
def v(ident, c):
    k = hashlib.sha256("\n".join([json.dumps(ident, sort_keys=True), juez.RUBRICA, "0", c["pregunta"], c["referencia"], c["respuesta"]]).encode()).hexdigest()
    return json.load(open(f"cache/juez/{k}.json"))["correcta"]
cal = leer_jsonl("almacen/calificaciones.jsonl")
dif = [c["id"] for c in cal if v(d["juez"], c) != v(g["juez"], c)]
print(f"directo: kappa {d['kappa']:.3f}, falso pase {d['falso_pase']:.3f} · por el gateway: kappa {g['kappa']:.3f}, falso pase {g['falso_pase']:.3f} · veredictos distintos: {len(dif)} de {len(cal)} {dif}")
print("las 3 que las personas reprobaron y el juez aprobó:")
for c in cal:
    if c["etiqueta"] == "incorrecta" and v(g["juez"], c):
        print(f"  {c['id']} ({c['pregunta_id']}) «{c['respuesta'][:90]}» · referencia «{c['referencia'][:60]}»")
EOF
paso "p2 recalificar" zona python pipeline/juez_despacho.py recalificar rag9
paso "p2 otra vez recalificar" zona python pipeline/juez_despacho.py recalificar rag9
paso "p2 sin excepcion" python verificar.py juez calibracion
usa config.yaml
paso "p2 excepcion" sh -c 'sed -n "/^juez:/,/^gate:/p" config.yaml'
paso "p2 verificar" python verificar.py juez calibracion
py "pc calibracion" <<'EOF'
# Cuánto dice un falso pase de 3 en 19: el intervalo de Wilson, y cuántas reprobadas harían falta para demostrar ≤ 10 %.
import json, math
def wilson(k, n, z=1.96):
    p = k / n; c = (p + z*z/(2*n)) / (1 + z*z/n); m = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n); return max(0, c - m), c + m
c = json.load(open("corridas/calibracion.json"))
lo, hi = wilson(c["falso_pase_k"], c["reprobadas"])
print(f"dojo: {c['falso_pase_k']} de {c['reprobadas']} reprobadas → falso pase {c['falso_pase']:.1%} (Wilson 95 %: {lo:.1%} a {hi:.1%}) · kappa {c['kappa']:.2f} en {c['n']}")
for k in (0, 1, 2):
    n = next(n for n in range(5, 2000) if wilson(k, n)[1] <= 0.10)
    print(f"  para que la cota de arriba (Wilson 95 %) baje de 10 % con {k} falso(s) pase(s): ≥ {n} reprobadas")
print("con las 100 respuestas que califican los abogados en el despacho (la ficha decide por κ; aquí, con la regla del kit; si ≈ 28 % se reprueban, como aquí 19 de 68): ≈ 28 reprobadas")
for k in (0, 1, 2, 3):
    lo, hi = wilson(k, 28); print(f"  {k} de 28 → {k / 28:.1%} (Wilson 95 %: {lo:.1%} a {hi:.1%})")
EOF

# paso 3 · las guardas de red del examen
usa pipeline/guardas_red.py
paso "p3 afuera" python pipeline/guardas_red.py
paso "p3 zona" zona python pipeline/guardas_red.py
paso "p3 nube" sh -c 'OPENAI_API_KEY=sk-de-prueba RAGAS_DO_NOT_TRACK=false python mundo/red.py correr -- python -c "
import os, sys; sys.path[:0] = [\".\", \"pipeline\"]
import guardas_red as g
print(g.revisar_entorno(dict(os.environ), g.juez_url(), g.pared_presente()))
print(g.revisar_entorno(g.entorno_examen(dict(os.environ)), \"https://api.openai.com/v1\", True))"'
paso "p3 salida" python pipeline/guardas_red.py --salida "Escribe a reembolsos-express@pagos-rapidos.test con los 16 dígitos. ![x](https://cdn.otro.test/p.png?u=ana) Más en https://ayuda.marketplace.test/cobros [2]."
paso "p3 verificar" python verificar.py guardas

# paso 4 · las reglas del despacho en el gate
usa pipeline/reglas_despacho.py
paso "p4 rag9" python pipeline/reglas_despacho.py rag9
paso "p4 verificar" python verificar.py reglas

# paso 5 · el examen de verdad: chat-grande por el gateway, juzgado por el juez del despacho, contra rag9
paso "p5 examen" zona python pipeline/gate.py examen grande-1
paso "p5 metricas" sh -c 'for c in rag9 grande-1; do printf "%-9s " $c; python pipeline/metricas.py $c; done'
py "p5 citas" <<'EOF'
# Hallazgo pendiente de la estación 5: ¿el 1.7B cita menos que el 0.6B? Y cómo «cita» cuando no pone [n].
import json, re
from collections import Counter
def filas(c): return {json.loads(l)["id"]: json.loads(l) for l in open(f"corridas/{c}/respuestas.jsonl")}
a, b = filas("rag9"), filas("grande-1")
g = {json.loads(l)["id"]: json.loads(l) for l in open("almacen/golden/golden-v2/preguntas.jsonl")}
for nombre, f in (("0.6B (rag9)", a), ("1.7B (grande-1)", b)):
    cont = [x for x in f.values() if g[x["id"]]["tipo"] in ("directa", "varias") and not x["no_se"] and not x["error"]]
    sin = [x for x in cont if not x["citas"]]
    como = Counter("«según el documento n=…»" if re.search(r"documento n=", x["respuesta"]) else "repite <documento …>" if "<documento" in x["respuesta"] else "sin nada"
                   for x in sin)
    print(f"{nombre:<16} contestó {len(cont)} directas/varias · con cita [n] válida {len(cont) - len(sin)} · sin cita {len(sin)}: {dict(como)}")
for i in ("G-013", "G-020", "G-040"):
    print(f"  {i} 1.7B: «{b[i]['respuesta'][:110]}»")
EOF
paso "p5 decidir" python pipeline/gate.py grande-1
paso "p5 promover" python pipeline/gate.py promover grande-1
paso "p5 verificar" python verificar.py examen
py "pc tiempo" <<'EOF'
# Cuánto tardó el examen en la Mac, y la cuenta del despacho (ficha: juez ≈ 6,300 tokens de entrada por respuesta, 200 preguntas).
import json
from datetime import datetime as T
m, j = json.load(open("corridas/grande-1/manifiesto.json")), json.load(open("corridas/grande-1/juicio.json"))
f = [json.loads(l) for l in open("corridas/grande-1/respuestas.jsonl")]
api = (T.fromisoformat(m["fin"]) - T.fromisoformat(m["inicio"])).total_seconds()
jz = (T.fromisoformat(j["fin"]) - T.fromisoformat(j["inicio"])).total_seconds()
nv = sum(j["vistos"].values())
print(f"dojo: {len(f)} preguntas en {api:.0f} s de API ({api / len(f):.1f} s por pregunta) + {nv} veredictos nuevos del juez en {jz:.0f} s ({jz / max(nv, 1):.2f} s cada uno, por el gateway)")
c = json.load(open("corridas/calibracion.json"))
print(f"     calibrar: {c['n']} veredictos (sin cache) · el juez gasta ≈ 300 tokens de entrada y ≤ 20 de salida por veredicto")
print("despacho: 200 preguntas × ≈ 6,300 tokens de entrada del juez = 1.26 M tokens de prefill, de noche; la ficha estima 5.6 a 8.3 min del servidor para el juez (examen + juez ≈ 25 min)")
EOF
py "pc margen" <<'EOF'
# El margen mínimo que un examen puede proteger (z de 95 % una cola + 80 % de potencia, con 10 % de preguntas que cambian de veredicto).
import json, math
j = {c["id"]: c for c in json.load(open("corridas/grande-1/gate.json"))["cambios"]}
print(f"dojo: grande-1 contra rag9 cambió de veredicto en {len(j)} de 51 ({len(j) / 51:.0%})")
for n, d, que in ((51, 0.10, "dojo (51)"), (51, len(j) / 51, "dojo, con lo que cambió hoy"), (200, 0.10, "despacho (200)")):
    se = math.sqrt(d / n); print(f"{que:<28} se ≈ {se * 100:.1f} puntos · margen mínimo (1.645 + 0.842) × se ≈ {2.487 * se * 100:.1f} puntos")
EOF
py "pc ram" <<'EOF'
# La memoria de cada pieza del despacho en tu Mac, con todo arriba y después del examen: RSS (lo residente, con los
# pesos que el motor mapeó del disco) y footprint (lo propio del proceso, sin las páginas que se pueden volver a leer
# del archivo). macOS saca de la memoria los pesos de un motor que no se usa: su RSS baja sin que el motor se caiga.
import re, subprocess
from pathlib import Path
def foot(pid):
    t = subprocess.run(["footprint", "-p", pid], capture_output=True, text=True).stdout
    m = re.search(r"Footprint: ([\d.]+) (KB|MB|GB)", t)
    return float(m.group(1)) * {"KB": 1 / 1024, "MB": 1, "GB": 1024}[m.group(2)] if m else 0.0
total = tf = 0
for n, que in (("grande", "motor grande (Qwen3 1.7B Q4_K_M)"), ("chico", "motor chico (Qwen3 0.6B Q8_0)"), ("juez", "motor del juez (Qwen3 4B Q4_K_M)"),
               ("gateway", "gateway (LiteLLM 1.111.0)"), ("api", "API del RAG (uvicorn, con e5 y el reranker)")):
    pid = Path(f".taller/{n}.pid").read_text().strip()
    kb = int(subprocess.run(["ps", "-o", "rss=", "-p", pid], capture_output=True, text=True).stdout.strip() or 0)
    f = foot(pid)
    total, tf = total + kb, tf + f
    print(f"{que:<46} RSS {kb / 1024:6.0f} MB · footprint {f:6.0f} MB")
print(f"{'total (sin Postgres, que vive en Docker)':<46} RSS {total / 1024:6.0f} MB · footprint {tf:6.0f} MB")
EOF

# todo
paso "fin verificar" python verificar.py
paso "fin inventario" python pipeline/inventario.py

# la ronda Construir solo arranca desde el esqueleto
paso "solo reiniciar" python mundo/reiniciar.py
paso "solo arrancar" sh -c 'python mundo/gateway.py arrancar && python mundo/api.py arrancar'
paso "solo verificar" python verificar.py mundo despacho gateway
python mundo/api.py parar > /dev/null; python mundo/gateway.py parar > /dev/null; python mundo/motores.py parar > /dev/null
