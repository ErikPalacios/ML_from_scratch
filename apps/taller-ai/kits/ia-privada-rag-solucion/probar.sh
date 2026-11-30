#!/usr/bin/env bash
# Corre el Guiado de la estación 5 de IA Privada en una carpeta limpia, como lo haría una persona, con los archivos de
# esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar. Incluye los comandos de los precálculos «En el dojo» (sección «pc …»), con números del kit.
# Uso: bash probar.sh <carpeta-vacía>    (≈ 15 min; crea su .venv con python3 e instala requirements.txt)
# Con DOJO_MODELOS=/otra/copia/modelo enlaza los modelos de ahí en vez de bajarlos (≈ 2.7 GB).
# Necesita llama-server 1.1.0+, Docker Desktop abierto y libres los puertos 4000, 5434, 8101, 8104 y 9932.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../ia-privada-rag"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
# un precálculo o una prueba en Python: el código llega por la entrada estándar, se guarda en .taller/ y se corre
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python ".taller/py-${n// /-}.py"; }
M=sk-dojo-despacho-6a2f0c91d4          # la maestra de la solución (gateway.env)
MK=dojo-motor-4e8a21                   # la clave de los motores (motores.env)

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude almacen --exclude modelo --exclude cache --exclude indices \
  --exclude resultados --exclude .respaldo --exclude .venv -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller
docker rm -f dojo-despacho-pg >/dev/null 2>&1

# paso 0 · el mundo
paso "p0 venv" sh -c 'python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt 2>&1 | grep -v "^\[notice\]"; .venv/bin/python --version; llama-server --version 2>&1 | grep -E "^version"'
source .venv/bin/activate
paso "p0 pip" sh -c 'pip show litellm prisma tokenizers | grep -E "^(Name|Version)"'
paso "p0 modelos" python mundo/modelos.py
paso "p0 listar" python mundo/modelos.py --listar
paso "p0 preparar" python mundo/preparar.py
paso "p0 crear" python mundo/crear.py
paso "p0 motores" python mundo/motores.py arrancar
py "p0 directo" <<'EOF2'
# Los dos motores, preguntados directo (con la clave de los motores): qué sirven y con cuánto contexto.
import json, urllib.request
for n, p in (("grande", 8101), ("chico", 8104)):
    d = json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{p}/props", headers={"Authorization": "Bearer dojo-motor-4e8a21"})))
    print(f"{n:<7} :{p} · {d['model_alias']} · {d['model_path'].split('/')[-1]} · n_ctx {d['default_generation_settings']['n_ctx']} · slots {d['total_slots']} · {d['build_info']}")
EOF2
paso "p0 afuera" sh -c 'printf "fuera de la zona, huggingface.co: HTTP "; curl -sS -m 10 -o /dev/null -w "%{http_code}\n" https://huggingface.co'
paso "p0 pared" python mundo/red.py probar
paso "p0 verificar" python verificar.py mundo
paso "p0 esqueleto" python verificar.py entorno gateway claves cliente

# paso 1 · gateway.env y gateway.yaml: el gateway en la zona
usa gateway.env
usa gateway.yaml
paso "p1 verificar entorno" python verificar.py entorno
paso "p1 arrancar" python mundo/gateway.py arrancar
paso "p1 log" sh -c 'grep -E "Found [0-9]+ migrations|Uvicorn running|Application startup complete" .taller/gateway.log | sed -E "s/^[0-9-]+ [0-9:,]+ - //" | cut -c1-140 | head -4; printf "líneas con \"Failed to fetch\" o \"fetch attempt\": "; grep -cE "Failed to fetch|fetch attempt" .taller/gateway.log || true'
paso "p1 sin clave" curl -s -w "\n[HTTP %{http_code}]" http://127.0.0.1:4000/v1/models
paso "p1 modelos" sh -c 'curl -s -H "Authorization: Bearer '"$M"'" http://127.0.0.1:4000/v1/models | python -m json.tool | grep -E "\"id\""'
paso "p1 pregunta" sh -c 'curl -s -D - -o /dev/null http://127.0.0.1:4000/v1/chat/completions -H "Authorization: Bearer '"$M"'" -H "Content-Type: application/json" -d "{\"model\": \"chat-grande\", \"messages\": [{\"role\": \"user\", \"content\": \"¿Qué es un reembolso?\"}], \"max_tokens\": 8}" | grep -iE "^(HTTP|x-litellm-(model-id|model-group|model-api-base|version|overhead-duration-ms|attempted-retries|attempted-fallbacks))" | tr -d "\r"'
paso "p1 model info" sh -c 'curl -s -H "Authorization: Bearer '"$M"'" http://127.0.0.1:4000/v1/model/info | python -c "import json, sys; [print(m[\"model_name\"], \"· id\", m[\"model_info\"][\"id\"], \"· max_input_tokens\", m[\"model_info\"].get(\"max_input_tokens\")) for m in json.load(sys.stdin)[\"data\"]]"'
paso "p1 sin tokenize" sh -c 'for r in /tokenize /props /v1/tokenize; do printf "gateway %-13s " $r; curl -s -o /dev/null -w "HTTP %{http_code}\n" -H "Authorization: Bearer '"$M"'" -H "Content-Type: application/json" -X POST -d "{\"content\": \"hola\"}" http://127.0.0.1:4000$r; done; printf "motor   /tokenize     "; curl -s -o /dev/null -w "HTTP %{http_code}\n" -H "Authorization: Bearer '"$MK"'" -H "Content-Type: application/json" -d "{\"content\": \"hola\"}" http://127.0.0.1:8101/tokenize'
paso "p1 contar" sh -c 'T="La devolución sin costo de envío requiere dos fotos del producto y una de la caja."; printf "motor (Qwen3): "; curl -s -H "Authorization: Bearer '"$MK"'" -H "Content-Type: application/json" -d "{\"content\": \"$T\"}" http://127.0.0.1:8101/tokenize | python -c "import json, sys; print(len(json.load(sys.stdin)[\"tokens\"]), \"tokens\")"; printf "gateway /utils/token_counter: "; curl -s -H "Authorization: Bearer '"$M"'" -H "Content-Type: application/json" -d "{\"model\": \"chat-grande\", \"prompt\": \"$T\"}" http://127.0.0.1:4000/utils/token_counter'
paso "p1 verificar" python verificar.py entorno gateway

# paso 2 · la clave de tu RAG
usa pipeline/claves.py
paso "p2 claves" python pipeline/claves.py
paso "p2 otra vez" python pipeline/claves.py
paso "p2 ver" python pipeline/claves.py --ver
paso "p2 rag.env" sh -c 'sed -E "s/(sk-[A-Za-z0-9]{3})[A-Za-z0-9_-]+/\1…/; s/^(SAL=.{4}).*/\1…/" rag.env'
paso "p2 no administra" sh -c 'K=$(grep ^CLAVE rag.env | cut -d= -f2); curl -s -w "\n[HTTP %{http_code}]" http://127.0.0.1:4000/key/generate -H "Authorization: Bearer $K" -H "Content-Type: application/json" -d "{}" | sed -E "s/(sk-[A-Za-z0-9]{3})[A-Za-z0-9_-]+/\1…/g" | cut -c1-240'
paso "p2 no salta" sh -c 'K=$(grep ^CLAVE rag.env | cut -d= -f2); curl -s -w "\n[HTTP %{http_code}]" http://127.0.0.1:8101/v1/chat/completions -H "Authorization: Bearer $K" -H "Content-Type: application/json" -d "{\"messages\": [{\"role\": \"user\", \"content\": \"hola\"}]}" | cut -c1-200'
paso "p2 verificar" python verificar.py claves

# paso 3 · el cliente del despacho y tu API detrás del gateway
paso "p3 esqueleto" python verificar.py cliente
usa pipeline/despacho.py
paso "p3 despacho" python pipeline/despacho.py
paso "p3 api" python mundo/api.py arrancar
paso "p3 pregunta" python pipeline/preguntar.py --persona ana.ruiz@marketplace.test "¿En qué horario atiende soporte por teléfono?"
paso "p3 eventos" python pipeline/preguntar.py --persona ana.ruiz@marketplace.test --eventos "¿Qué productos no se pueden devolver?"
paso "p3 verificar" python verificar.py cliente api
py "pc tokens" <<'EOF'
# Cuánto se equivoca contar con tiktoken (lo que hace /utils/token_counter del gateway) en vez del tokenizer de Qwen3:
# los 152 chunks del corpus, contados de las dos formas; y el motor de control en 10 de ellos.
import json, sys, urllib.request
sys.path.insert(0, "pipeline")
from _comun import corpus
from despacho import contador
M, MK = "sk-dojo-despacho-6a2f0c91d4", "dojo-motor-4e8a21"
def post(url, cuerpo, clave):
    req = urllib.request.Request(url, json.dumps(cuerpo).encode(), {"Content-Type": "application/json", "Authorization": f"Bearer {clave}"})
    return json.load(urllib.request.urlopen(req, timeout=60))
textos = [c["texto"] for c in corpus()["chunks"].values()]
qwen = [len(contador().encode(t, add_special_tokens=False).ids) for t in textos]
tik = [post("http://127.0.0.1:4000/utils/token_counter", {"model": "chat-grande", "prompt": t}, M)["total_tokens"] for t in textos]
motor = [len(post("http://127.0.0.1:8101/tokenize", {"content": t}, MK)["tokens"]) for t in textos[:10]]
print(f"{len(textos)} chunks: Qwen3 (local) {sum(qwen):,} tokens · tiktoken (el gateway) {sum(tik):,} · diferencia {sum(tik) - sum(qwen):+,} ({(sum(tik) - sum(qwen)) / sum(qwen):+.1%})")
print(f"control: en 10 chunks, el motor cuenta {sum(motor):,} y el tokenizer local {sum(qwen[:10]):,} (iguales: {motor == qwen[:10]})")
d = sorted(((t - q) / q, q, t, i) for i, (q, t) in enumerate(zip(qwen, tik)))
for r, q, t, i in (d[0], d[-1]):
    print(f"  extremo: {list(corpus()['chunks'])[i]}: Qwen3 {q}, tiktoken {t} ({r:+.0%})")
EOF
py "pc ram" <<'EOF'
# La memoria (RSS) de cada pieza del despacho en tu Mac, con todo arriba y la API ya usada.
import subprocess
from pathlib import Path
total = 0
for n, que in (("grande", "motor grande (llama-server, Qwen3 1.7B Q4_K_M)"), ("chico", "motor chico (llama-server, Qwen3 0.6B Q8_0)"),
               ("gateway", "gateway (LiteLLM 1.111.0)"), ("api", "API del RAG (uvicorn, con e5 y el reranker)")):
    pid = Path(f".taller/{n}.pid").read_text().strip()
    kb = int(subprocess.run(["ps", "-o", "rss=", "-p", pid], capture_output=True, text=True).stdout.strip() or 0)
    total += kb
    print(f"{que:<48} {kb / 1024:7.0f} MB")
print(f"{'total (sin Postgres, que vive en Docker)':<48} {total / 1024:7.0f} MB")
EOF

# paso 4 · cuánto cuesta el gateway
usa pipeline/medir.py
py "p4 cache" <<'EOF'
# Por qué medir.py manda "cache_prompt": false: el mismo prompt dos veces al motor, con y sin la cache de prompts.
import sys, time
sys.path.insert(0, "pipeline")
from llm import Cliente
class SinCache(Cliente):
    def _cuerpo(self, *a, **k): return {**super()._cuerpo(*a, **k), "cache_prompt": False}
p = [{"role": "user", "content": "Resume en una frase: " + " ".join(f"La cláusula {i} del contrato dice que el plazo de entrega es de {i} días hábiles." for i in range(40))}]
for nombre, c in (("con cache (lo normal)", Cliente(url="http://127.0.0.1:8101/v1", clave="dojo-motor-4e8a21", modelo="qwen3-1.7b")),
                  ("cache_prompt: false", SinCache(url="http://127.0.0.1:8101/v1", clave="dojo-motor-4e8a21", modelo="qwen3-1.7b"))):
    ts = []
    for _ in range(3):
        "".join(c.chat_stream(p, 1, 0.0))
        ts.append(c.ultima.ttft_s * 1000 if c.ultima.ttft_s else c.ultima.segundos * 1000)
    print(f"{nombre:<22} {c.ultima.tokens_prompt} tokens de prompt · primer token en 3 vueltas: " + ", ".join(f"{t:.0f} ms" for t in ts))
EOF
paso "p4 medir" python mundo/red.py correr -- python pipeline/medir.py
paso "p4 verificar" python verificar.py medir
py "pc sobrecosto" <<'EOF'
# El sobrecosto del gateway medido en tu Mac contra el presupuesto de la ficha (≈ 20 ms de red y gateway de 2,000 ms).
import json
d = json.load(open("resultados/medir.json"))
difs = sorted(g["ttft_ms"] - x["ttft_ms"] for x, g in zip(d["directo"], d["gateway"]))
oh = sorted(g["overhead_ms"] for g in d["gateway"])
r = d["resumen"]
print(f"{d['meta']['n']} preguntas de dev · TTFT p50: directo {r['directo']['ttft_p50']:.0f} ms, por el gateway {r['gateway']['ttft_p50']:.0f} ms")
print(f"gateway − directo, pregunta por pregunta: mediana {r['sobrecosto_pareado_ms']:+.1f} ms · de {difs[0]:+.0f} a {difs[-1]:+.0f} ms")
print(f"x-litellm-overhead-duration-ms (lo que LiteLLM dice que agregó antes de llamar al motor): mediana {oh[len(oh) // 2]:.1f} ms · de {oh[0]:.1f} a {oh[-1]:.1f} ms")
print(f"presupuesto de la ficha: ≈ 20 ms de red y gateway en 2,000 ms ({20 / 2000:.0%}); en el dojo el sobrecosto es {r['sobrecosto_pareado_ms'] / r['directo']['ttft_p50']:.1%} del TTFT directo")
EOF
py "pc ventana" <<'EOF'
# Cuánto ocupan los prompts reales de tu RAG (las 14 de dev, contados por el motor) en la ventana de 8,192 tokens.
import json
d = json.load(open("resultados/medir.json"))
t = sorted(f["tokens_prompt"] for f in d["directo"])
print(f"prompts del RAG (14 de dev): mínimo {t[0]:,} · mediana {t[len(t) // 2]:,} · máximo {t[-1]:,} tokens, + hasta 256 de respuesta")
print(f"en 8,192: el más largo ocupa {(t[-1] + 256) / 8192:.0%} · con un respaldo de 1,024 de contexto no caben {sum(x > 1024 for x in t)} de {len(t)}")
EOF

# paso 5 · el inventario de la zona
usa pipeline/inventario.py
paso "p5 lsof" sh -c 'lsof -nP -iTCP -sTCP:LISTEN | awk "NR == 1 || \$9 ~ /:(8101|8104|4000|9932|5434)\$/"'
paso "p5 inventario" python pipeline/inventario.py
paso "p5 registro de python" python mundo/red.py correr -- env DOJO_SALIDAS=.taller/prueba-salidas.log python -c "
import urllib.request
try:
    urllib.request.urlopen('https://huggingface.co', timeout=5)
except Exception as e:
    print(type(e).__name__, e)
print(open('.taller/prueba-salidas.log').read().strip())"
paso "p5 verificar" python verificar.py salidas

# paso 6 · el simulacro: se cae el motor grande
usa pipeline/respaldo.py
paso "p6 simulacro" python mundo/red.py correr -- python pipeline/respaldo.py
paso "p6 log" sh -c 'printf "líneas del log del gateway sobre el respaldo o el motor caído (sin las migraciones): "; grep -vE "migration|└─" .taller/gateway.log | grep -ciE "fallback|refused|connecterror|cooldown" || true'
paso "p6 verificar" python verificar.py respaldo registro
py "p6 registro" <<'EOF'
# Las filas del registro del gateway (/spend/logs) de esta sesión: quién (seudónimo), qué clave, qué modelo contestó.
import json, urllib.request
req = urllib.request.Request("http://127.0.0.1:4000/spend/logs/v2?page_size=200&start_date=2026-01-01%2000:00:00&end_date=2030-01-01%2000:00:00",
                             headers={"Authorization": "Bearer sk-dojo-despacho-6a2f0c91d4"})
filas = json.load(urllib.request.urlopen(req))["data"]
cuenta = {}
for f in filas:
    k = (f.get("end_user") or "(sin user)", (f.get("metadata") or {}).get("user_api_key_alias") or "(maestra)", f.get("model_id") or "-")
    cuenta[k] = cuenta.get(k, 0) + 1
for (u, a, m), n in sorted(cuenta.items(), key=lambda x: -x[1]):
    print(f"{n:4} filas · user {u:<20} · clave {a:<9} · contestó {m}")
f = next(f for f in filas if f.get("end_user", "").startswith("u-"))
print("una fila:", json.dumps({k: f.get(k) for k in ("end_user", "model_group", "model_id", "prompt_tokens", "completion_tokens", "messages", "response")}, ensure_ascii=False))
EOF

# todo
paso "fin verificar" python verificar.py
paso "fin cortes" python pipeline/inventario.py

# la ronda Construir solo arranca desde el esqueleto
paso "solo reiniciar" python mundo/reiniciar.py
paso "solo motores" python mundo/motores.py arrancar
paso "solo verificar" python verificar.py mundo entorno
python mundo/motores.py parar > /dev/null
