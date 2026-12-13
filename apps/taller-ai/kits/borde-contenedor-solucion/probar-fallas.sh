#!/usr/bin/env bash
# Las 7 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X, el
# síntoma con verificar.py, la confirmación con un comando, el arreglo (como lo haría la persona) y romper --verificar, que
# vuelve a N/N. Deja cada salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 15 s; sin Docker)
# Las líneas de la salida que empiezan con «### » van con dos espacios delante (como en probar.sh).
set -uo pipefail
D="${1:?uso: bash probar-fallas.sh <la carpeta de probar.sh>}"; LOG="$D-fallas.log"
: > "$LOG"
cd "$D" || exit 1
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | sed -u 's/^### /  ### /' | tee -a "$LOG"; echo >> "$LOG"; }
regresa() { mv entrada/anteriores/"$1"-*."$2" entrada/"$1"."$2" && rmdir entrada/anteriores; }
export -f regresa

paso "antes" python3 verificar.py

# 1 · engine-en-imagen: el Dockerfile copia un engine ya construido
paso "engine-en-imagen romper" python3 romper.py --mostrar --falla engine-en-imagen
paso "engine-en-imagen sintoma" python3 verificar.py scripts imagen
paso "engine-en-imagen rehacer" python3 pipeline/imagen.py
paso "engine-en-imagen confirma" sh -c 'grep -n "engine" imagen/Dockerfile imagen/.dockerignore | grep -v ":#"; python3 -c "import json; d = json.load(open(\"entrada/imagen.json\")); print(\"sospechosos\", d[\"sospechosos\"]); print([c for c in d[\"capas\"] if \"engine\" in c[\"creada_por\"]])"'
paso "engine-en-imagen arreglo" sh -c 'python3 - <<EOF
from pathlib import Path
p = Path("imagen/Dockerfile")
p.write_text(p.read_text().replace("# el engine ya construido: así la Jetson no espera minutos en el primer arranque\nCOPY modelo/resnet50-fp16.engine /opt/dojo/modelo/\n", ""))
i = Path("imagen/.dockerignore")
s = i.read_text()
i.write_text(s.replace("**/libcudart*\n", "**/*.engine\n**/libcudart*\n"))
EOF
grep -n "engine" imagen/Dockerfile imagen/.dockerignore | grep -v ":#"; regresa imagen json && python3 pipeline/imagen.py && python3 pipeline/contenedor.py | tail -1'
paso "engine-en-imagen verificar" python3 romper.py --verificar

# 2 · sin-digest: la base va por tag
paso "sin-digest romper" python3 romper.py --mostrar --falla sin-digest
paso "sin-digest sintoma" python3 verificar.py scripts
paso "sin-digest confirma" sh -c 'grep -n "^ARG BASE\|^FROM" imagen/Dockerfile; grep -n "^BASE_" caso.env'
paso "sin-digest arreglo" sh -c 'D=$(grep "^BASE_DIGEST=" caso.env | cut -d= -f2); sed -i "" "s|^ARG BASE=nvcr.io/nvidia/l4t-base:r32.7.1\$|ARG BASE=nvcr.io/nvidia/l4t-base:r32.7.1@$D|" imagen/Dockerfile && grep -n "^ARG BASE" imagen/Dockerfile'
paso "sin-digest verificar" python3 romper.py --verificar

# 3 · amd64: la imagen se construyó para amd64
paso "amd64 romper" python3 romper.py --mostrar --falla amd64
paso "amd64 sintoma" python3 verificar.py imagen
paso "amd64 rehacer" python3 pipeline/imagen.py
paso "amd64 confirma" sh -c 'python3 -c "import json; i = json.load(open(\"entrada/imagen.json\"))[\"imagen\"]; print(i[\"os\"], i[\"arquitectura\"], i[\"etiqueta\"])"; grep -n "^PLATAFORMA" caso.env'
paso "amd64 arreglo" sh -c 'regresa imagen json && python3 pipeline/imagen.py && python3 pipeline/contenedor.py | tail -1'
paso "amd64 verificar" python3 romper.py --verificar

# 4 · sin-volumen: correr.sh ya no monta el volumen de los engines
paso "sin-volumen romper" python3 romper.py --mostrar --falla sin-volumen
paso "sin-volumen sintoma" python3 verificar.py scripts arranques
paso "sin-volumen rehacer" sh -c 'python3 pipeline/arranques.py; python3 pipeline/contenedor.py | tail -2'
paso "sin-volumen confirma" sh -c 'grep -n "/motores" jetson/correr.sh; for f in entrada/anteriores/arranque-2-*.txt entrada/arranque-2.txt; do echo "== $f"; grep -E "^(engine |s_arranque|volumen|en_el_volumen)" "$f"; done'
paso "sin-volumen arreglo" sh -c 'python3 - <<EOF
from pathlib import Path
p = Path("jetson/correr.sh")
p.write_text(p.read_text().replace("# (sin volumen: el contenedor se lleva todo lo suyo y no deja nada regado en la Jetson)\n",
                                   "[ -z \"\$SINVOL\" ] && ARGS+=(-v \"\$VOL:/motores\")\n"))
EOF
bash -n jetson/correr.sh && grep -n "VOL:/motores" jetson/correr.sh && regresa arranque-2 txt && python3 pipeline/arranques.py && python3 pipeline/contenedor.py | tail -1'
paso "sin-volumen verificar" python3 romper.py --verificar

# 5 · daemon-json: daemon_json.py escribe un daemon.json nuevo
paso "daemon-json romper" python3 romper.py --mostrar --falla daemon-json
paso "daemon-json sintoma" python3 verificar.py scripts
paso "daemon-json confirma" sh -c 'grep -n "nuevo = " jetson/daemon_json.py; T=$(mktemp -d); cp mundo/daemon-json-jetpack461.json $T/daemon.json; python3 jetson/daemon_json.py --archivo $T/daemon.json --agregar 192.168.1.7:5005 > /dev/null; echo "== así quedaría /etc/docker/daemon.json"; cat $T/daemon.json; rm -rf $T'
paso "daemon-json arreglo" sh -c 'python3 - <<EOF
from pathlib import Path
p = Path("jetson/daemon_json.py")
p.write_text(p.read_text().replace("    nuevo = {}                                               # un daemon.json limpio, solo con lo que pide la estación",
                                   "    nuevo = json.loads(json.dumps(antes))                    # una copia: lo de antes se queda tal cual (runtimes, default-runtime…)"))
EOF
grep -n "nuevo = " jetson/daemon_json.py'
paso "daemon-json verificar" python3 romper.py --verificar

# 6 · cuda-en-imagen: el Dockerfile instala CUDA
paso "cuda-en-imagen romper" python3 romper.py --mostrar --falla cuda-en-imagen
paso "cuda-en-imagen sintoma" python3 verificar.py scripts
paso "cuda-en-imagen confirma" sh -c 'grep -n "cuda" imagen/Dockerfile | grep -v ":#"; grep -n "cuda-10.2" mundo/csv-jetpack461/cuda.csv'
paso "cuda-en-imagen arreglo" sh -c 'sed -i "" "s/ cuda-cudart-10-2 \\\\/ \\\\/" imagen/Dockerfile && grep -n "python3-numpy" imagen/Dockerfile'
paso "cuda-en-imagen verificar" python3 romper.py --verificar

# 7 · memoria-corta: la prueba de sobrecosto corrió con --memory 512m
paso "memoria-corta romper" python3 romper.py --mostrar --falla memoria-corta
paso "memoria-corta sintoma" python3 verificar.py contenedor listo
paso "memoria-corta rehacer" python3 pipeline/contenedor.py
paso "memoria-corta confirma" sh -c 'grep -n "^MEMORIA_PRUEBA_MB" caso.env; sed -n "/^### dentro\$/,/^### fin/p" entrada/sobrecosto.txt | grep -E "^(codigo|oom|memoria|segundos|cgroup_pico_mb|cgroup_limite_mb|interrumpido)"'
paso "memoria-corta arreglo" sh -c 'sed -i "" "s/^MEMORIA_PRUEBA_MB=512/MEMORIA_PRUEBA_MB=1536/" caso.env && grep -n "^MEMORIA_PRUEBA_MB" caso.env && regresa sobrecosto txt && python3 pipeline/contenedor.py'
paso "memoria-corta verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
