#!/usr/bin/env bash
# Corre el Guiado de la estación 10 del RAG en una carpeta limpia, como lo haría una persona, con los archivos de esta
# solución, y deja cada salida real en <carpeta>.log. Es el kit recién descomprimido: el esqueleto en su lugar.
# Uso: bash probar.sh <carpeta-vacía>   (crea su .venv con python3; necesita Docker Desktop, llama-server 1.1.0+ e
# internet para pip y las imágenes). Con DOJO_MODELOS=/otra/copia/modelo enlaza los modelos de ahí (≈ 3.9 GB).
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../rag-empaquetado"
D="$1"; LOG="$D.log"
(cd "$D" 2>/dev/null && docker compose down -v --remove-orphans >/dev/null 2>&1)
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { cp "$SOL/$1" "$1"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude almacen --exclude modelo --exclude cache --exclude indices --exclude corridas --exclude .venv -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
docker compose down -v --remove-orphans >/dev/null 2>&1   # otra pila rag-c11 de antes (el nombre del proyecto es el mismo)
docker image rm -f dojo-rag/api:1 >/dev/null 2>&1

# paso 0 · el mundo
paso "p0 venv" sh -c 'python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt 2>&1 | grep -v "^\[notice\]"; .venv/bin/python --version; llama-server --version 2>&1 | grep -E "^version"; docker version --format "Docker {{.Server.Version}} ({{.Server.Os}}/{{.Server.Arch}})"; docker compose version'
source .venv/bin/activate
paso "p0 imagenes" python mundo/imagenes.py
paso "p0 modelos" python mundo/modelos.py
paso "p0 crear" python mundo/crear.py
paso "p0 verificar" python verificar.py mundo
paso "p0 esqueleto" python verificar.py imagen

# precálculos (en el dojo y en C11; los supuestos de C11 van escritos en cada comando)
paso "pc imagen" python -c "
import json, os
c = json.load(open('mundo/modelos.json'))
mb = lambda k: sum(a['bytes'] for a in c[k]['archivos'].values()) / 1e6
api = mb('e5') + mb('reranker') + mb('llm'); todo = api + mb('juez')
venv = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk('.venv') for f in fs) / 1e6
print(f'dojo: los modelos que usa la pila: e5 {mb(\"e5\"):.0f} + reranker {mb(\"reranker\"):.0f} + LLM {mb(\"llm\"):.0f} = {api:.0f} MB; con el juez, modelo/ pesa {todo:.0f} MB; .venv/ {venv:.0f} MB')
print(f'dojo: sin .dockerignore, un COPY . . metería ≈ {(todo + venv) / 1e3:.1f} GB a la imagen')
print(f'C11:  los vectores de 7.5 M chunks × 384 × 4 bytes = {7.5e6 * 384 * 4 / 1e9:.1f} GB (estación 5): con el índice adentro, cada corpus nuevo sería una imagen nueva de > 11.5 GB')"
paso "pc memoria" python -c "
n_ctx, capas, kv, dim, b = 8192, 28, 8, 128, 2
kvc = n_ctx * capas * 2 * kv * dim * b
print(f'dojo: caché KV = {n_ctx:,} tokens × {capas} capas × 2 (K y V) × {kv} cabezas × {dim} × {b} bytes = {kvc / 2**20:.0f} MiB')
pesos = 804753632                                   # el .gguf (Q8_0), mapeado: cuenta en el límite del contenedor
copia = pesos - 151936 * 1024 * 34 // 32            # llama.cpp en CPU reacomoda todo menos la tabla de embeddings
propia = kvc + copia + 36 * 2**20
print(f'dojo: + copia de los pesos reacomodada para la CPU ≈ {copia / 2**20:.0f} MiB + buffers ≈ 36 MiB → ≈ {propia / 2**30:.2f} GiB propios')
print(f'dojo: + el archivo de pesos mapeado, {pesos / 2**20:.0f} MiB → ≈ {(propia + pesos) / 2**30:.2f} GiB contra el límite: 4 GiB deja margen')
print(f'dojo: con 32,768 tokens de contexto, la caché sola sería {kvc * 4 / 2**30:.1f} GiB')
kv8 = 8 * 8192 * 32 * 2 * 8 * 128 * 2
print(f'C11:  (supuesto: un modelo de 8 B en FP16 con 32 capas y 8 cabezas KV, 8 peticiones de 8,192) pesos ≈ 16 GB + caché KV {kv8 / 2**30:.0f} GiB ≈ {16 + kv8 / 1e9:.0f} GB: una GPU de 48 GB, en la plataforma, no en este compose')"

# paso 1 · la imagen
usa Dockerfile; usa .dockerignore
paso "p1 build" sh -c '/usr/bin/time -p docker build --no-cache -q -t dojo-rag/api:1 . 2>&1 | grep -E "^(sha256|real)"'
paso "p1 tamano" sh -c 'docker image ls dojo-rag/api:1 --format "dojo-rag/api:1 · {{.Size}}"; docker image ls python --format "{{.Repository}}:{{.Tag}} · {{.Size}}" | grep 3.13-slim; docker history dojo-rag/api:1 --format "{{.Size}}\t{{.CreatedBy}}" | grep -v "0B" | cut -c1-110'
paso "p1 adentro" docker run --rm --entrypoint sh dojo-rag/api:1 -c 'id; ls /app; stat -c "%U %n" /app/indices /app/cache; echo "archivos adentro: $(find /app/indices /app/cache -mindepth 1 | wc -l)"'
paso "p1 cache" sh -c 'echo "# un cambio de código, $(date +%s)" >> pipeline/prueba.py; /usr/bin/time -p docker build --progress=plain -t dojo-rag/api:1 . 2>&1 | grep -E "^#[0-9]+ (\[[0-9]/[0-9]\]|CACHED|DONE)|^real" | grep -v "load \|internal\|exporting" | cut -c1-90; sed -i "" "\$d" pipeline/prueba.py; docker build -q -t dojo-rag/api:1 . > /dev/null'
paso "p1 verificar" python verificar.py imagen

# paso 2 · el índice, en su volumen
usa compose.yaml; usa pipeline/indexar.py
docker build -q -t dojo-rag/api:1 . > /dev/null
paso "p2 indexar" docker compose run --rm indexar
paso "p2 otra vez" docker compose run --rm indexar
paso "p2 volumen" sh -c 'docker volume ls --filter name=rag-c11 --format "{{.Name}} ({{.Driver}})"; docker run --rm -v rag-c11_indices:/i:ro --entrypoint sh dojo-rag/api:1 -c "ls -ln /i | tail -n +2; cat /i/c11-e5-2026-11-22/huella.json"'
paso "p2 verificar" python verificar.py indice

# paso 3 · el LLM en su contenedor
paso "p3 llm" sh -c '/usr/bin/time -p docker compose up -d --wait llm 2>&1 | grep -E "Healthy|real"; docker compose ps llm --format "{{.Service}} · {{.Status}} · puertos: {{.Ports}}"'
paso "p3 memoria" sh -c 'docker stats --no-stream --format "{{.Name}} {{.MemUsage}}" rag-c11-llm-1; docker compose exec -T llm sh -c "grep -E \"^(anon|file) \" /sys/fs/cgroup/memory.stat | awk \"{printf \\\"%s %.0f MiB\\n\\\", \\\$1, \\\$2/1048576}\"; echo memory.max \$(( \$(cat /sys/fs/cgroup/memory.max) / 1048576 )) MiB"'
paso "p3 props" sh -c 'docker compose exec -T llm sh -c "curl -s -H \"Authorization: Bearer \$LLAMA_API_KEY\" http://127.0.0.1:8080/props" | python -c "import json,sys; p=json.load(sys.stdin); print(\"model_path:\", p[\"model_path\"], \"· n_ctx:\", p[\"default_generation_settings\"][\"n_ctx\"])"; docker compose exec -T llm sh -c "curl -s -o /dev/null -w \"sin llave: HTTP %{http_code}\n\" http://127.0.0.1:8080/v1/models; curl -s -o /dev/null -w \"/health sin llave: HTTP %{http_code}\n\" http://127.0.0.1:8080/health"'
paso "p3 mac" python mundo/servidor.py arrancar llm
paso "p3 ttft" sh -c '
mkdir -p .taller; cat > .taller/ttft.py <<"P"
import json, statistics, sys
sys.path.insert(0, "pipeline")
import llm
c = llm.Cliente(timeout=120)
texto = open("almacen/corpus/vigente.json").read()[:3200]
msgs = [{"role": "user", "content": "Resume en una línea:\n" + texto}]
c.chat_stream(msgs, 8, 0.0); list(c.chat_stream(msgs, 8, 0.0))
ts = []
for i in range(5):
    m = [{"role": "user", "content": f"({i}) Resume en una línea:\n" + texto}]
    list(c.chat_stream(m, 8, 0.0)); ts.append(c.ultima.ttft_s * 1000)
print(f"{sys.argv[1]}: prompt de {c.ultima.tokens_prompt} tokens · primer token mediana {statistics.median(ts):.0f} ms ({min(ts):.0f}–{max(ts):.0f})")
P
python .taller/ttft.py "tu Mac (llama-server con Metal)"
docker compose run --rm --no-deps -v ./.taller/ttft.py:/tmp/t.py:ro -v ./almacen:/app/almacen:ro --entrypoint python api /tmp/t.py "el contenedor (llama-server en CPU)" 2>&1 | grep -v telemetry'
paso "p3 pico" sh -c 'docker compose exec -T llm sh -c "echo pico de memoria: \$(( \$(cat /sys/fs/cgroup/memory.peak) / 1048576 )) MiB de \$(( \$(cat /sys/fs/cgroup/memory.max) / 1048576 ))"; docker inspect rag-c11-llm-1 --format "reinicios: {{.RestartCount}} · OOMKilled: {{.State.OOMKilled}}"'
paso "p3 verificar" python verificar.py llm

# paso 4 · lista de verdad, la red y los secretos
usa pipeline/listo.py
paso "p4 up" sh -c 'docker compose build -q api && /usr/bin/time -p docker compose up -d --wait 2>&1 | grep -E "Healthy|Exited|real"; docker compose ps -a --format "{{.Service}} · {{.Status}} · {{.Ports}}"'
paso "p4 listo" sh -c 'curl -s 127.0.0.1:9932/listo | python -m json.tool --no-ensure-ascii'
paso "p4 pregunta" sh -c 'python pipeline/preguntar.py --persona elena.cruz@marketplace.test "¿En cuánto tiempo se reembolsa un cobro duplicado?" 2>&1 | tail -2'
paso "p4 llave mala" sh -c 'docker compose exec -T api python -c "import sys; sys.path.insert(0, \"pipeline\"); import llm; print(llm.Cliente(clave=\"otra\").modelos())" 2>&1 | grep -v telemetry | tail -1; docker compose exec -T api python pipeline/listo.py 2>&1 | grep -v telemetry'
paso "p4 red" sh -c 'docker compose ps api --format "api publica: {{.Ports}}"; docker compose exec -T llm curl -sS -m 4 -o /dev/null https://huggingface.co 2>&1 | head -1; curl -s -m 3 -o /dev/null -w "desde tu Mac al LLM: %{http_code}\n" http://127.0.0.1:8080/health || true'
paso "p4 verificar" python verificar.py listo red secretos

# paso 5 · el mismo examen, en el contenedor
paso "p5 servidores" python mundo/servidor.py arrancar
paso "p5 api mac" sh -c 'docker compose rm -sf api 2>&1 | tail -1; python mundo/api.py arrancar'
paso "p5 calibrar" python pipeline/juez.py calibrar
paso "p5 base" sh -c 'python pipeline/correr.py mac && python pipeline/juez.py mac && python pipeline/gate.py promover mac'
paso "p5 contenedor" sh -c 'python mundo/api.py parar; python mundo/servidor.py parar llm; docker compose up -d --wait 2>&1 | tail -1'
paso "p5 examen" python pipeline/gate.py examen contenedor
paso "p5 diferencias" python -c "
import json
a = {json.loads(l)['id']: json.loads(l) for l in open('corridas/mac/respuestas.jsonl')}
b = {json.loads(l)['id']: json.loads(l) for l in open('corridas/contenedor/respuestas.jsonl')}
ctx = sum(a[i]['contexto'] != b[i]['contexto'] for i in a); resp = [i for i in a if a[i]['respuesta'] != b[i]['respuesta']]
print(f'{len(a)} preguntas: {ctx} con otro contexto (retrieval), {len(resp)} con otra respuesta (el LLM)')
for i in resp[:4]:
    print(f'  {i} · mac: «{a[i][\"respuesta\"][:70]}»\n         contenedor: «{b[i][\"respuesta\"][:70]}»')
p = lambda xs, q: sorted(xs)[min(len(xs) - 1, round(q * (len(xs) - 1)))]
for n, d in (('mac', a), ('contenedor', b)):
    t = [r['ms']['ttft'] for r in d.values() if r['ms'].get('ttft') and not r['no_se']]
    print(f'primer token ({n}, solo las que llaman al LLM): p50 {p(t, .5):.0f} ms · p95 {p(t, .95):.0f} ms · {sum(x > 2500 for x in t)} de {len(t)} pasan de 2,500 ms')"
paso "p5 pico" sh -c 'docker compose exec -T llm sh -c "echo pico de memoria del LLM: \$(( \$(cat /sys/fs/cgroup/memory.peak) / 1048576 )) MiB de \$(( \$(cat /sys/fs/cgroup/memory.max) / 1048576 ))"; docker inspect rag-c11-llm-1 --format "reinicios: {{.RestartCount}} · OOMKilled: {{.State.OOMKilled}}"'
paso "p5 verificar" python verificar.py examen

# todo
paso "fin verificar" python verificar.py

# la ronda Construir solo arranca desde el esqueleto
paso "solo reiniciar" python mundo/reiniciar.py
paso "solo verificar" python verificar.py mundo imagen
