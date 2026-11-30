#!/usr/bin/env bash
# Corre el Guiado de la estación 4 de IA Privada en una carpeta limpia, como lo haría una persona, con los archivos de
# esta solución, y deja cada salida real en <carpeta>.log. Es el kit recién descomprimido: el esqueleto en su lugar.
# Uso: bash probar.sh <carpeta-vacía> <venv con requirements.txt>     (≈ 20 min: las dos pruebas de reparto, 5 cada una)
# Necesita Docker Desktop abierto (Postgres) y los puertos 4000, 5433 y 8101–8104 libres.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../ia-privada-gateway"
D="$1"; VENV="$(cd "$2" && pwd)"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
# config.yaml por pasos: el 2 sin lo del paso 4 (precios y cuota) y con el reparto por omisión (simple-shuffle)
config_paso() {
  python - "$SOL/config.yaml" "$1" > config.yaml <<'EOF'
import re, sys
s, paso = open(sys.argv[1]).read(), int(sys.argv[2])
if paso < 4:
    s = re.sub(r", input_cost_per_token: [\d.]+, output_cost_per_token: [\d.]+", "", s)
    s = re.sub(r"\n\s+(input|output)_cost_per_token: .*", "", s)
    s = re.sub(r"\n\s+max_end_user_budget_id: .*", "", s)
    s = re.sub(r"\n  user_header_mappings:.*?litellm_user_role: customer", "", s, flags=re.S)
if paso < 5:
    s = s.replace("routing_strategy: least-busy                  # a la copia con menos llamadas en curso (paso 5: medido contra simple-shuffle)",
                  "routing_strategy: simple-shuffle              # al azar: la que la documentación recomienda (el paso 5 la mide)")
print(s, end="")
EOF
}

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude resultados --exclude .respaldo --exclude .venv -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
ln -s "$VENV" .venv
mkdir -p .taller
source .venv/bin/activate
docker rm -f dojo-gateway-pg >/dev/null 2>&1

# paso 0 · el mundo
paso "p0 version" python --version
paso "p0 pip" sh -c 'pip show litellm prisma | grep -E "^(Name|Version)"'
paso "p0 preparar" python mundo/preparar.py
paso "p0 motores" python mundo/motores.py arrancar
paso "p0 verificar" python verificar.py mundo
paso "p0 esqueleto" python verificar.py entorno config
paso "p0 directo" sh -c 'curl -s -H "Authorization: Bearer dojo-vllm-5c1e9a" http://127.0.0.1:8101/v1/models | python -c "import json, sys; d = json.load(sys.stdin)[\"data\"][0]; print(d[\"id\"], \"·\", d[\"root\"], \"· max_model_len\", d[\"max_model_len\"])"; curl -s -H "Authorization: Bearer dojo-vllm-5c1e9a" http://127.0.0.1:8104/v1/models | python -c "import json, sys; d = json.load(sys.stdin)[\"data\"][0]; print(d[\"id\"], \"·\", d[\"root\"], \"· max_model_len\", d[\"max_model_len\"])"'

# precálculos (las cuentas, con los números de la ficha escritos en cada comando)
paso "pc cuota" python -c "
salida_min, activas, t_in, t_out = 7200, 100, 6000, 500          # capacidad de salida de 3 L40S · la mitad de 200 personas · una pregunta
q = salida_min / activas                                          # tokens de salida por minuto por persona
print(f'salida por persona: {salida_min:,} ÷ {activas} = {q:.0f} tokens/min · en tokens totales: {q:.0f} ÷ {t_out} × {t_in + t_out:,} = {q / t_out * (t_in + t_out):,.0f} tokens/min')
print(f'una pregunta pesa {t_in + t_out:,}: con una ventana de 1 minuto de {q / t_out * (t_in + t_out):,.0f}, no cabe ni una ({(t_in + t_out) / (q / t_out * (t_in + t_out)):.1f} veces la ventana)')
for cub in (3, 5):
    print(f'cubeta de {cub}: tpm_limit = {cub} × {t_in + t_out:,} = {cub * (t_in + t_out):,}')
print(f'la cuota sostenida, por hora: {q / t_out * (t_in + t_out):,.0f} × 60 = {q / t_out * (t_in + t_out) * 60:,.0f} tokens = {q / t_out * (t_in + t_out) * 60 / (t_in + t_out):.2f} preguntas/h (típico en el pico: 3.75)')"
paso "pc pico" python -c "
pico_h, t, capacidad = 750, 27, 7200                               # preguntas en la hora pico · segundos por respuesta · tokens de salida/min de 3 L40S
print(f'hora pico: {pico_h} preguntas/h = {pico_h / 3600:.3f}/s; a la vez en promedio (Little): {pico_h / 3600:.3f} × {t} = {pico_h / 3600 * t:.1f}, ≈ {pico_h / 3600 * t / 3:.1f} por copia')
print(f'salida pedida: {pico_h} × 500 ÷ 60 = {pico_h * 500 / 60:,.0f} tokens/min de {capacidad:,} = {pico_h * 500 / 60 / capacidad:.1%}')
print(f'con una copia fuera: 2 copias × 2 lugares a 20 tokens/s × 3,600 ÷ {t} s = {2 * 2 * 3600 / t:.0f} preguntas/h, contra {pico_h} en el pico')"
paso "pc registro" python -c "
dia, dias, kb = 3000, 90, 1.0                                     # preguntas al día · días de retención · KB por fila (supuesto)
print(f'{dia:,} preguntas/día × {dias} días = {dia * dias:,} filas · a {kb} KB por fila ≈ {dia * dias * kb * 1024 / 1e6:.0f} MB')"

# paso 1 · gateway.env
usa gateway.env
paso "p1 verificar" python verificar.py entorno

# paso 2 · config.yaml y arrancar
config_paso 2
paso "p2 verificar config" python verificar.py config
paso "p2 arrancar" python mundo/gateway.py arrancar
paso "p2 log" sh -c 'grep -E "LiteLLM: Proxy initialized|Started server|Application startup complete|Uvicorn running|migrat|Found [0-9]+ migrations" .taller/gateway.log | sed -E "s/^[0-9-]+ [0-9:,]+ - //" | head -8'
paso "p2 sin clave" curl -s -w "\n[HTTP %{http_code}]" http://127.0.0.1:4000/v1/models
paso "p2 modelos" sh -c 'curl -s -H "Authorization: Bearer sk-dojo-maestra-9d41c7e2b8" http://127.0.0.1:4000/v1/models | python -m json.tool | grep -E "\"id\""'
paso "p2 pregunta" sh -c 'curl -s -D - -o /dev/null http://127.0.0.1:4000/v1/chat/completions -H "Authorization: Bearer sk-dojo-maestra-9d41c7e2b8" -H "Content-Type: application/json" -d "{\"model\": \"chat-grande\", \"messages\": [{\"role\": \"user\", \"content\": \"¿Qué es una pena convencional?\"}], \"max_tokens\": 8}" | grep -iE "^(HTTP|x-litellm-(model-id|model-group|model-api-base|version|response-duration-ms|overhead-duration-ms|attempted-retries))" | tr -d "\r"'
paso "p2 overhead" python -c "
import sys; sys.path.insert(0, '.')
from mundo.comun import gw, maestra
xs = []
for i in range(20):                                                # 20 preguntas cortas: lo que agrega el gateway en cada una
    st, d, h = gw('/v1/chat/completions', {'model': 'chat-grande', 'messages': [{'role': 'user', 'content': f'Hola {i}'}], 'max_tokens': 4}, maestra())
    xs.append(float(h['x-litellm-overhead-duration-ms']))
s = sorted(xs)
print(f'overhead del gateway en 20 preguntas: p50 {s[9]:.1f} ms · máx {s[-1]:.1f} ms · la primera {xs[0]:.1f} ms')"
paso "p2 verificar" python verificar.py gateway copias

# paso 3 · claves por app
usa pipeline/claves.py
cp "$KIT/mundo/esqueleto/pipeline/claves.py" .taller/claves-esq.py
python - <<'EOF'
# el paso 3 todavía no tiene presupuesto(): la del esqueleto
import re
sol, esq = open("pipeline/claves.py").read(), open(".taller/claves-esq.py").read()
f = lambda s: re.search(r"\ndef presupuesto\(\).*?(?=\n\ndef )", s, re.S).group(0)
open("pipeline/claves.py", "w").write(sol.replace(f(sol), f(esq)))
EOF
paso "p3 claves" python pipeline/claves.py
paso "p3 listar" python pipeline/claves.py --listar
paso "p3 webui" sh -c 'sed -E "s/(sk-[A-Za-z0-9]{3})[A-Za-z0-9_-]+/\1…/" webui.env'
paso "p3 webui admin" sh -c 'K=$(grep OPENAI_API_KEY webui.env | cut -d= -f2); curl -s -w "\n[HTTP %{http_code}]" http://127.0.0.1:4000/key/generate -H "Authorization: Bearer $K" -H "Content-Type: application/json" -d "{}" | sed -E "s/(sk-[A-Za-z0-9]{3})[A-Za-z0-9_-]+/\1…/g" | cut -c1-260'
paso "p3 sonda chico" sh -c 'K=$(python -c "import json; print(json.load(open(\"claves.local.json\"))[\"sonda\"])"); curl -s -w "\n[HTTP %{http_code}]" http://127.0.0.1:4000/v1/chat/completions -H "Authorization: Bearer $K" -H "Content-Type: application/json" -d "{\"model\": \"chat-chico\", \"messages\": [{\"role\": \"user\", \"content\": \"Hola\"}], \"max_tokens\": 4}" | sed -E "s/(sk-[A-Za-z0-9]{3})[A-Za-z0-9_-]+/\1…/g" | cut -c1-300'
paso "p3 verificar" python verificar.py claves

# paso 4 · la cuota por persona
paso "p4 sin cuota" python mundo/preguntar.py ana
usa cuota.env
usa pipeline/claves.py
paso "p4 claves" python pipeline/claves.py
config_paso 4
paso "p4 arrancar" python mundo/gateway.py arrancar
paso "p4 cuota" python mundo/preguntar.py beto
paso "p4 otra" python mundo/preguntar.py carla
paso "p4 936" python mundo/preguntar.py ficha-936 1 --tpm 936
paso "p4 verificar" python verificar.py config cuota

# paso 5 · el reparto
usa pipeline/reparto.py
paso "p5 shuffle" python pipeline/reparto.py
config_paso 5
paso "p5 arrancar" python mundo/gateway.py arrancar
paso "p5 least" python pipeline/reparto.py
paso "p5 comparar" python pipeline/reparto.py --comparar
paso "p5 verificar" python verificar.py reparto

# paso 6 · respaldo y registro
usa pipeline/respaldo.py
paso "p6 simulacro" python pipeline/respaldo.py
paso "p6 log" sh -c 'grep -E "cooldown|Retrying|fallback" .taller/gateway.log | sed -E "s/^[0-9:]+ - //" | cut -c1-220 | head -6'
paso "p6 registro" sh -c 'K=$(grep OPENAI_API_KEY webui.env | cut -d= -f2); ID=$(curl -s http://127.0.0.1:4000/v1/chat/completions -H "Authorization: Bearer $K" -H "Content-Type: application/json" -H "X-OpenWebUI-User-Id: ana" -d "{\"model\": \"chat-grande\", \"max_tokens\": 8, \"messages\": [{\"role\": \"user\", \"content\": \"¿Qué dice el expediente GIRASOL-7 sobre la renta?\"}]}" | python -c "import json, sys; print(json.load(sys.stdin)[\"id\"])"); sleep 15; curl -s "http://127.0.0.1:4000/spend/logs?request_id=$ID" -H "Authorization: Bearer sk-dojo-maestra-9d41c7e2b8" | python -c "import json, sys; f = json.load(sys.stdin)[0]; print({k: f.get(k) for k in (\"end_user\", \"model_group\", \"model_id\", \"prompt_tokens\", \"completion_tokens\", \"spend\", \"request_duration_ms\", \"messages\", \"response\")}); print(\"¿GIRASOL-7 en la fila?\", \"GIRASOL-7\" in json.dumps(f))"'
paso "p6 verificar" python verificar.py respaldo registro

# todo
paso "fin verificar" python verificar.py

# la ronda Construir solo arranca desde el esqueleto
paso "solo reiniciar" python mundo/reiniciar.py
paso "solo motores" python mundo/motores.py arrancar
paso "solo verificar" python verificar.py mundo entorno
python mundo/motores.py parar > /dev/null
