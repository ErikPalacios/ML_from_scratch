#!/usr/bin/env bash
# Prueba las 6 fallas de romper.py una por una, en la carpeta que dejó probar.sh (todo en verde): rompe, muestra lo que
# ve la persona (los checks que caen y la salida real), aplica el arreglo de la página y cierra con --verificar.
# Deja cada salida en <carpeta>-fallas.log (secciones «### falla · qué»).
# Uso: bash probar-fallas.sh <carpeta-de-probar.sh>    (≈ 60 min)
set -uo pipefail
D="$1"; LOG="${LOG:-$D-fallas.log}"
: > "$LOG"
cd "$D"
source .venv/bin/activate
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
zona() { python mundo/red.py correr -- "$@"; }
A=$(python -c "import json; print(json.load(open('servidor/estado.json'))['actual'])")
B=$(python -c "import json; print(json.load(open('servidor/estado.json'))['anterior'])")

paso "antes" python verificar.py

# 1 · el USB dañado
paso "usb-danado · romper" python romper.py --mostrar --falla usb-danado
paso "usb-danado · verificar" python verificar.py usb
paso "usb-danado · revisar" zona python pipeline/instalar.py revisar servidor/usb/despacho-$A
paso "usb-danado · arreglo" python mundo/usb.py copiar despacho-$A
paso "usb-danado · cerrar" python romper.py --verificar

# 2 · otra llave
paso "otra-llave · romper" python romper.py --mostrar --falla otra-llave
paso "otra-llave · verificar" python verificar.py usb
paso "otra-llave · llaves" python mundo/llaves.py ver
paso "otra-llave · arreglo" python mundo/llaves.py confiar
paso "otra-llave · cerrar" python romper.py --verificar

# 3 · latest a mano en el servidor
paso "latest-a-mano · romper" python romper.py --mostrar --falla latest-a-mano
paso "latest-a-mano · verificar" python verificar.py instalada
paso "latest-a-mano · estado" python mundo/pila.py estado
paso "latest-a-mano · arreglo" zona python pipeline/instalar.py instalar servidor/usb/despacho-$A
paso "latest-a-mano · cerrar" python romper.py --verificar

# 4 · el motor baja el modelo al arrancar
paso "baja-de-internet · romper" python romper.py --mostrar --falla baja-de-internet
paso "baja-de-internet · verificar" python verificar.py pila
paso "baja-de-internet · en el servidor" sh -c 'DOCKER_CONFIG=$PWD/.docker DOCKER_HOST=tcp://127.0.0.1:23750 docker run --rm --pull never --network despacho_pila ghcr.io/ggml-org/llama.cpp:server-b12767 -hf ggml-org/Qwen3-0.6B-GGUF:Q8_0 --port 8080 2>&1 | grep -E "HTTPLIB|failed to load|exiting" | head -4'
paso "baja-de-internet · arreglo" sh -c 'sed -i "" "s|\"-hf\", \"ggml-org/Qwen3-0.6B-GGUF:Q8_0\"|\"-m\", \"/modelos/chat/Qwen3-0.6B-Q8_0.gguf\"|" pila/compose.yaml && grep -n "\"-m\"" pila/compose.yaml'
paso "baja-de-internet · cerrar" python romper.py --verificar

# 5 · sin la versión anterior
paso "sin-anterior · romper" python romper.py --mostrar --falla sin-anterior
paso "sin-anterior · verificar" python verificar.py regreso
paso "sin-anterior · regresar" zona python pipeline/instalar.py regresar
paso "sin-anterior · arreglo" sh -c "python mundo/red.py correr -- python pipeline/instalar.py instalar servidor/usb/despacho-$B && python mundo/red.py correr -- python pipeline/instalar.py instalar servidor/usb/despacho-$A"
paso "sin-anterior · cerrar" python romper.py --verificar

# 6 · la llave en el paquete
paso "llave-en-el-paquete · romper" python romper.py --mostrar --falla llave-en-el-paquete
paso "llave-en-el-paquete · verificar" python verificar.py pila usb
paso "llave-en-el-paquete · revisar" zona python pipeline/instalar.py revisar servidor/usb/despacho-$A
paso "llave-en-el-paquete · arreglo" sh -c "rm -r pila/llaves && python mundo/llaves.py rotar && python mundo/usb.py copiar despacho-$A"
paso "llave-en-el-paquete · cerrar" python romper.py --verificar

paso "despues" python verificar.py
