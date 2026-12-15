#!/usr/bin/env bash
# Prueba las 6 fallas sobre la carpeta que dejó probar.sh: vuelve a poner los cinco archivos de la solución (probar.sh
# termina con el esqueleto de la ronda Construir solo) y levanta la pila; luego cada falla se mete con romper.py, se ve
# cómo se nota y qué check la detecta, se cierra con su arreglo documentado y romper.py --verificar la da por buena.
# Al final, una con --restaurar. Deja cada salida real en <carpeta>-fallas.log.
# Uso: bash probar.sh /ruta/x && bash probar-fallas.sh /ruta/x
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
D="$1"; LOG="$D-fallas.log"; : > "$LOG"
cd "$D"; source .venv/bin/activate
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
envset() { sed -i "" "s|^$2=.*|$2=$3|" "$1"; echo "$1: $2=$3"; }
for f in Dockerfile .dockerignore compose.yaml pipeline/indexar.py pipeline/listo.py; do cp "$SOL/$f" "$f"; done
python mundo/servidor.py arrancar llm > /dev/null
docker compose up -d --build --wait > /dev/null 2>&1
paso "f0 sano" python verificar.py --rapido

# 1 · la API busca al LLM en localhost
paso "loc romper" python romper.py --mostrar --falla llm-localhost
paso "loc ps" sh -c 'sleep 75; docker compose ps -a --format "{{.Service}} · {{.Status}}"; curl -s 127.0.0.1:9932/listo | python -m json.tool --no-ensure-ascii'
paso "loc verificar" python verificar.py listo
paso "loc arreglo" sh -c "$(declare -f envset); envset rag.env LLM_URL http://llm:8080/v1 && docker compose up -d --wait 2>&1 | tail -1"
paso "loc cerrar" python romper.py --verificar

# 2 · la llave rotada en un solo lado
paso "llave romper" python romper.py --mostrar --falla llave-rotada
paso "llave ps" sh -c 'docker compose ps --format "{{.Service}} · {{.Status}}"; python pipeline/preguntar.py --persona elena.cruz@marketplace.test "¿En cuánto tiempo se reembolsa un cobro duplicado?" 2>&1 | tail -2'
paso "llave verificar" python verificar.py listo secretos
paso "llave arreglo" sh -c "$(declare -f envset); envset llm.env LLAMA_API_KEY \$(grep ^LLM_CLAVE= rag.env | cut -d= -f2) && docker compose up -d --wait 2>&1 | tail -1"
paso "llave cerrar" python romper.py --verificar

# 3 · el contexto que no cabe en la memoria
paso "ctx romper" python romper.py --mostrar --falla contexto-grande
paso "ctx ps" sh -c 'sleep 45; docker compose ps -a --format "{{.Service}} · {{.Status}}"; docker inspect rag-c11-llm-1 --format "reinicios={{.RestartCount}}"; echo "docker events del LLM en el último minuto:"; docker events --since 60s --until 0s --filter container=rag-c11-llm-1 --filter event=oom --filter event=die --format "{{.Action}} {{index .Actor.Attributes \"exitCode\"}}" | sort | uniq -c'
paso "ctx verificar" python verificar.py llm
paso "ctx arreglo" sh -c "$(declare -f envset); envset llm.env LLAMA_ARG_CTX_SIZE 8192 && docker compose up -d --wait 2>&1 | tail -1"
paso "ctx cerrar" python romper.py --verificar

# 4 · llegó el corpus de hoy
paso "corpus romper" python romper.py --mostrar --falla corpus-nuevo
paso "corpus listo" sh -c 'curl -s -o /dev/null -w "/listo: HTTP %{http_code}\n" 127.0.0.1:9932/listo; curl -s 127.0.0.1:9932/listo | python -c "import json,sys; print(json.load(sys.stdin)[\"revisiones\"][\"indice\"])"'
paso "corpus verificar" python verificar.py listo
paso "corpus indexar" sh -c 'docker compose up -d --wait 2>&1 | tail -1; docker compose logs --no-log-prefix indexar 2>&1 | grep -v telemetry | tail -1; curl -s 127.0.0.1:9932/listo | python -c "import json,sys; print(json.load(sys.stdin)[\"revisiones\"][\"indice\"])"'
paso "corpus reiniciar" sh -c 'docker compose restart api 2>&1 | tail -1; docker compose up -d --wait 2>&1 | tail -1; curl -s -o /dev/null -w "/listo: HTTP %{http_code}\n" 127.0.0.1:9932/listo'
paso "corpus cerrar" python romper.py --verificar

# 5 · config.yaml cambió y la imagen no
paso "cfg romper" python romper.py --mostrar --falla config-sin-reconstruir
paso "cfg adentro" sh -c 'echo "tu carpeta: $(grep -E "^\s+max_tokens:" config.yaml | head -1)"; echo "el contenedor: $(docker compose exec -T api grep -E "^\s+max_tokens:" config.yaml | head -1)"'
paso "cfg verificar" python verificar.py imagen
paso "cfg arreglo" sh -c '/usr/bin/time -p docker compose up -d --build --wait 2>&1 | grep -E "Healthy|real" | tail -2'
paso "cfg cerrar" python romper.py --verificar

# 6 · otra API en el puerto
paso "otra romper" python romper.py --mostrar --falla otra-api
paso "otra ps" sh -c 'docker compose ps -a --format "{{.Service}} · {{.Status}}"; curl -s 127.0.0.1:9932/listo | python -c "import json,sys; d=json.load(sys.stdin); print(\"contesta en 9932:\", d[\"donde\"])"'
paso "otra verificar" python verificar.py red
paso "otra arreglo" sh -c 'python mundo/api.py parar; docker compose up -d --wait 2>&1 | tail -1'
paso "otra cerrar" python romper.py --verificar

# restaurar sin arreglar
paso "res romper" python romper.py --falla llave-rotada
paso "res restaurar" python romper.py --restaurar
paso "fin" python verificar.py --rapido
docker compose down -v > /dev/null 2>&1; python mundo/servidor.py parar > /dev/null
