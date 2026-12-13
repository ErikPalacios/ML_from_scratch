#!/usr/bin/env bash
# Las 6 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X,
# el síntoma con verificar.py, la confirmación, el arreglo (como lo haría la persona) y romper --verificar. Deja cada
# salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh> <carpeta de la estación 4>    (≈ 30 s; Docker con python:3.6-slim)
set -uo pipefail
D="$1"; LOG="$D-fallas.log"
A4="$(cd "${2:?uso: bash probar-fallas.sh <carpeta de probar.sh> <carpeta de la estación 4>}" && pwd)"
: > "$LOG"
cd "$D" || exit 1
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
caso() { sed -i '' "s/^$1=[^ ]*/$1=$2/" caso.env; }
rehacer() { python3 pipeline/motores.py > /dev/null && python3 pipeline/exactitud.py > /dev/null && python3 pipeline/tabla.py; }

paso "antes" python3 verificar.py

# 1 · opset18: OPSET_MAX=18 en caso.env
paso "opset18 romper" python3 romper.py --mostrar --falla opset18
paso "opset18 sintoma" python3 verificar.py mundo
paso "opset18 confirma" sh -c 'grep -n "^OPSET_MAX" caso.env; sed -n "/^### onnx/,/^### alto/p" mundo/muestras/variantes/construir-opset18.txt | grep -E "^(productor|opset|✗)"'
caso OPSET_MAX 13
paso "opset18 arreglo" grep -n "^OPSET_MAX" caso.env
paso "opset18 verificar" python3 romper.py --verificar

# 2 · workspace: WORKSPACE_MIB=3072 en caso.env
paso "workspace romper" python3 romper.py --mostrar --falla workspace
paso "workspace sintoma" python3 verificar.py mundo
paso "workspace confirma" sh -c 'grep -nE "^(WORKSPACE_MIB|RESERVA_CONSTRUIR_MIB|LIBRE_SIN_ESCRITORIO_MIB)=" caso.env; awk -F"[=#]" "/^WORKSPACE_MIB=/ {w = \$2} /^RESERVA_CONSTRUIR_MIB=/ {r = \$2} /^LIBRE_SIN_ESCRITORIO_MIB=/ {l = \$2} END {print \"workspace + reserva = \" w + r \" MiB; sin escritorio quedan \" l}" caso.env'
caso WORKSPACE_MIB 1024
paso "workspace arreglo" grep -n "^WORKSPACE_MIB" caso.env
paso "workspace verificar" python3 romper.py --verificar

# 3 · bgr: jetson/preprocess.py voltea los canales
paso "bgr romper" python3 romper.py --mostrar --falla bgr
paso "bgr sintoma" python3 verificar.py scripts
paso "bgr confirma" sh -c "grep -n 'convert(\"RGB\")' jetson/preprocess.py; shasum -a 256 jetson/preprocess.py '$A4/mundo/preprocess.py' | sed 's|$A4|~/dojo-a4|' | cut -c1-16,65-; sed -n '/^### resumen/,/^### fin/p' mundo/muestras/variantes/evaluar-fp16-bgr.txt | sed -n '2,4p'"
paso "bgr arreglo" sh -c "cp '$A4/mundo/preprocess.py' jetson/preprocess.py && shasum -a 256 jetson/preprocess.py | cut -c1-16 && grep -n 'convert(\"RGB\")' jetson/preprocess.py"
paso "bgr verificar" python3 romper.py --verificar

# 4 · py37: time.perf_counter_ns() en jetson/evaluar.py
paso "py37 romper" python3 romper.py --mostrar --falla py37
paso "py37 sintoma" python3 verificar.py scripts
paso "py37 confirma" docker run --rm python:3.6-slim python3 -c "import time; print(time.perf_counter_ns())"
paso "py37 arreglo" sh -c "sed -i '' 's/time\\.perf_counter_ns() \\/ 1e9/time.perf_counter()/g' jetson/evaluar.py && grep -n 'perf_counter' jetson/evaluar.py"
paso "py37 docker" docker run --rm -v "$PWD/jetson:/jetson:ro" python:3.6-slim python3 -c "compile(open('/jetson/evaluar.py', encoding='utf-8').read(), 'evaluar.py', 'exec'); print('evaluar.py compila en', __import__('sys').version.split()[0])"
  'python3 -c "compile(open(\"/jetson/evaluar.py\", encoding=\"utf-8\").read(), \"evaluar.py\", \"exec\")" && python3 /jetson/evaluar.py --help | head -2'
paso "py37 verificar" python3 romper.py --verificar

# 5 · 5w: una medición nueva de fp16 en el modo de 5 W
paso "5w romper" python3 romper.py --mostrar --falla 5w
paso "5w sintoma" python3 verificar.py medir tabla listo
paso "5w confirma" sh -c 'ls entrada/anteriores/; for f in entrada/anteriores/medir-fp16-*.txt entrada/medir-fp16.txt; do echo "$f: $(grep "NV Power Mode" "$f") · $(grep -o "Throughput: [0-9.]* qps" "$f") · engine $(sed -n "/^### engine/,/^### nvpmodel/p" "$f" | sed -n "s/^sha256 //p" | cut -c1-16)"; done'
paso "5w rehacer" rehacer
paso "5w arreglo" sh -c 'mv entrada/anteriores/medir-fp16-*.txt entrada/medir-fp16.txt && rmdir entrada/anteriores && python3 pipeline/motores.py > /dev/null && python3 pipeline/exactitud.py > /dev/null && python3 pipeline/tabla.py | tail -1'
paso "5w verificar" python3 romper.py --verificar

# 6 · labels: entrada/contrato/labels.json en orden alfabético
paso "labels romper" python3 romper.py --mostrar --falla labels
paso "labels sintoma" python3 verificar.py contrato capturas
paso "labels confirma" sh -c 'head -c 120 entrada/contrato/labels.json; echo; shasum -a 256 entrada/contrato/labels.json | cut -c1-16; python3 -c "import json; print(\"export.json dice:\", json.load(open(\"entrada/contrato/export.json\"))[\"labels_sha256\"][:16])"'
paso "labels arreglo" sh -c 'cp mundo/muestras/contrato/labels.json entrada/contrato/labels.json && rehacer() { python3 pipeline/motores.py > /dev/null && python3 pipeline/exactitud.py > /dev/null && python3 pipeline/tabla.py | tail -1; } && rehacer'
paso "labels verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
