#!/usr/bin/env bash
# Las 6 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X,
# el síntoma con verificar.py, la confirmación, el arreglo (como lo haría la persona) y romper --verificar. Deja cada
# salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 1 min: verificar.py corre antes y después de cada una)
set -uo pipefail
D="$1"; LOG="$D-fallas.log"
: > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
caso() { sed -i '' "s/^$1=[^#]*/$1=$2/" caso.env; }
rehacer() { python3 pipeline/cabe.py >/dev/null && python3 pipeline/tabla.py | grep -A2 "^## La decisión" | tail -1; }

paso "antes" python3 verificar.py

# 1 · bf16: VLLM_DTYPE=bfloat16 en caso.env
paso "bf16 romper" python3 romper.py --mostrar --falla bf16
paso "bf16 sintoma" python3 verificar.py cabe
paso "bf16 confirma" sh -c 'grep -n "^VLLM_DTYPE" caso.env; python3 pipeline/cabe.py | grep "^- "'
caso VLLM_DTYPE half
paso "bf16 arreglo" rehacer
paso "bf16 verificar" python3 romper.py --verificar

# 2 · util-uno: UTIL=1.0
paso "util-uno romper" python3 romper.py --mostrar --falla util-uno
paso "util-uno sintoma" python3 verificar.py cabe
paso "util-uno confirma" sh -c 'grep -n "^UTIL\|^WINDOWS_MIB" caso.env; python3 pipeline/cabe.py | sed -n "3,5p"'
caso UTIL 0.90
paso "util-uno arreglo" rehacer
paso "util-uno verificar" python3 romper.py --verificar

# 3 · max-len-17b: CONTEXTO_17B=4096
paso "max-len-17b romper" python3 romper.py --mostrar --falla max-len-17b
paso "max-len-17b sintoma" python3 verificar.py cabe
paso "max-len-17b confirma" sh -c 'grep -n "^CONTEXTO" caso.env; python3 pipeline/cabe.py | grep "fp16-17b"'
caso CONTEXTO_17B 1024
paso "max-len-17b arreglo" rehacer
paso "max-len-17b verificar" python3 romper.py --verificar

# 4 · con-thinking: el examen de awq-vllm con el razonamiento prendido
paso "con-thinking romper" python3 romper.py --mostrar --falla con-thinking
paso "con-thinking sintoma" python3 verificar.py entrada
paso "con-thinking confirma" sh -c 'grep -c "<think>" entrada/awq-vllm/examen.json; grep -m2 -B1 "<think>" entrada/awq-vllm/examen.json | cut -c1-90; ls entrada/anteriores/'
paso "con-thinking arreglo" sh -c 'mv entrada/anteriores/awq-vllm-examen-*.json entrada/awq-vllm/examen.json && rmdir entrada/anteriores && python3 pipeline/tabla.py | grep "^| awq-vllm"'
paso "con-thinking verificar" python3 romper.py --verificar

# 5 · captura-otra: la captura de awq-vllm de otra laptop
paso "captura-otra romper" python3 romper.py --mostrar --falla captura-otra
paso "captura-otra sintoma" python3 verificar.py entrada
paso "captura-otra confirma" sh -c 'grep -A1 "^### windows-antes" entrada/*/captura.txt | grep -v "^--"; ls entrada/anteriores/'
paso "captura-otra arreglo" sh -c 'mv entrada/anteriores/awq-vllm-captura-*.txt entrada/awq-vllm/captura.txt && rmdir entrada/anteriores && python3 pipeline/tabla.py | grep "^| awq-vllm"'
paso "captura-otra verificar" python3 romper.py --verificar

# 6 · puerto-abierto: motor.sh publica el puerto en todas las interfaces
paso "puerto-abierto romper" python3 romper.py --mostrar --falla puerto-abierto
paso "puerto-abierto sintoma" python3 verificar.py scripts
paso "puerto-abierto confirma" sh -c 'grep -n -- "-p [0-9]" laptop/motor.sh'
paso "puerto-abierto arreglo" sh -c "sed -i '' 's/-p 8000:8000/-p 127.0.0.1:8000:8000/' laptop/motor.sh && grep -n -- '-p 127' laptop/motor.sh"
paso "puerto-abierto verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
