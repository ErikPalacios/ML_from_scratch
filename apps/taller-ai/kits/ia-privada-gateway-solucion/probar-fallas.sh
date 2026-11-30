#!/usr/bin/env bash
# Prueba cada falla de romper.py sobre la carpeta que dejó probar.sh (con la solución puesta otra vez), y deja cada
# salida real en <carpeta>-fallas.log: la historia, lo que dice verificar.py, el comando que la confirma y el cierre.
# Uso: bash probar-fallas.sh <carpeta de probar.sh>     (≈ 25 min: cada falla de config reinicia el gateway dos veces)
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
D="$1"; LOG="$D-fallas.log"
: > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
cd "$D"
source .venv/bin/activate
# probar.sh terminó con el esqueleto (reiniciar.py borró la base): la solución de vuelta, sus resultados del respaldo,
# el gateway (crea sus tablas otra vez) y las claves
for f in gateway.env config.yaml cuota.env pipeline/claves.py pipeline/reparto.py pipeline/respaldo.py; do cp "$SOL/$f" "$f"; done
cp -R "$(ls -d .respaldo/tuyo-* | tail -1)/resultados" resultados
python mundo/motores.py arrancar > /dev/null
python mundo/gateway.py arrancar
python pipeline/claves.py > /dev/null
paso "sano" python verificar.py

M="sk-dojo-maestra-9d41c7e2b8"
confirma() {   # el comando que confirma cada falla (el mismo que trae su página)
  case "$1" in
    cuota-de-la-ficha) sh -c 'grep TPM_PERSONA cuota.env; curl -s http://127.0.0.1:4000/budget/info -H "Authorization: Bearer '"$M"'" -H "Content-Type: application/json" -d "{\"budgets\": [\"abogada\"]}" | python -c "import json, sys; b = json.load(sys.stdin)[0]; print({k: b[k] for k in (\"budget_id\", \"tpm_limit\", \"rpm_limit\", \"max_budget\", \"budget_duration\")})"' ;;
    respaldo-a-internet) sh -c 'grep -nE "chat-nube|openai/|fallbacks" config.yaml' ;;
    maestra-en-webui) sh -c 'K=$(grep OPENAI_API_KEY webui.env | cut -d= -f2); curl -s -w "\n[HTTP %{http_code}]" http://127.0.0.1:4000/key/generate -H "Authorization: Bearer $K" -H "Content-Type: application/json" -d "{\"key_alias\": \"cualquiera\"}" | sed -E "s/(sk-[A-Za-z0-9]{3})[A-Za-z0-9_-]+/\1…/g" | cut -c1-200' ;;
    copia-caida) sh -c 'python mundo/motores.py estado; K=$(grep OPENAI_API_KEY webui.env | cut -d= -f2); for i in 1 2 3 4 5 6; do curl -s -D - -o /dev/null http://127.0.0.1:4000/v1/chat/completions -H "Authorization: Bearer $K" -H "Content-Type: application/json" -d "{\"model\": \"chat-grande\", \"messages\": [{\"role\": \"user\", \"content\": \"Hola\"}], \"max_tokens\": 4}" | grep -iE "^(HTTP|x-litellm-model-id|x-litellm-attempted-retries)" | tr -d "\r" | tr "\n" " "; echo; done' ;;
    registro-con-texto) sh -c 'grep -nE "store_prompts|turn_off_message_logging" config.yaml; K=$(grep OPENAI_API_KEY webui.env | cut -d= -f2); ID=$(curl -s http://127.0.0.1:4000/v1/chat/completions -H "Authorization: Bearer $K" -H "Content-Type: application/json" -H "X-OpenWebUI-User-Id: ana" -d "{\"model\": \"chat-grande\", \"max_tokens\": 8, \"messages\": [{\"role\": \"user\", \"content\": \"¿Qué dice el expediente GIRASOL-7 sobre la renta?\"}]}" | python -c "import json, sys; print(json.load(sys.stdin)[\"id\"])"); sleep 15; curl -s "http://127.0.0.1:4000/spend/logs?request_id=$ID" -H "Authorization: Bearer '"$M"'" | python -c "import json, sys; f = json.load(sys.stdin)[0]; t = json.dumps(f, ensure_ascii=False); i = t.find(\"GIRASOL-7\"); print(\"¿GIRASOL-7 en la fila?\", i >= 0); print(\"…\" + t[max(0, i - 120):i + 60] + \"…\" if i >= 0 else \"\")"' ;;
    timeout-corto) sh -c 'grep -n request_timeout config.yaml; python mundo/preguntar.py ana 1 --salida 100; python mundo/preguntar.py ana 1 --salida 500' ;;
  esac
}

for f in cuota-de-la-ficha respaldo-a-internet maestra-en-webui copia-caida registro-con-texto timeout-corto; do
  paso "$f romper" python romper.py --mostrar --falla "$f"
  paso "$f verificar" python verificar.py
  paso "$f confirma" confirma "$f"
  paso "$f revelar" python romper.py --revelar
done
paso "final" python verificar.py
python mundo/gateway.py parar > /dev/null
python mundo/motores.py parar > /dev/null
