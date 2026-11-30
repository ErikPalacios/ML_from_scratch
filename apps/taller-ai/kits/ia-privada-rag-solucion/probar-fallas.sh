#!/usr/bin/env bash
# Prueba las 6 fallas de romper.py sobre la carpeta que dejó probar.sh (con la solución puesta otra vez), y deja cada
# salida real en <carpeta>-fallas.log: la historia (romper.py --mostrar), lo que dice verificar.py, el comando que la
# confirma, el arreglo documentado y romper.py --verificar, que la da por buena y restaura. Al final, una falla
# escondida que se deshace con --restaurar.
# Uso: bash probar.sh /ruta/x && bash probar-fallas.sh /ruta/x     (≈ 40 min: cada falla corre verificar.py 3 veces)
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
D="$1"; LOG="$D-fallas.log"
: > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
cd "$D"
source .venv/bin/activate
MK=dojo-motor-4e8a21

# ---------------------------------------------------------------- ayudas: los arreglos y lo que confirma cada falla
motores_env() { python -c "import sys; sys.path.insert(0, '.'); from mundo.comun import editar_env, MOTORES_ENV; editar_env('$1', '$2', MOTORES_ENV)"; echo "motores.env: $1=$2"; }
reinicia() { for n in "$@"; do python mundo/motores.py parar "$n" > /dev/null; python mundo/motores.py arrancar "$n"; done; }
sin_grande() {   # una pregunta a la API con el motor grande caído; después, el grande de vuelta
  python mundo/motores.py parar grande > /dev/null
  python pipeline/preguntar.py --persona "$1" "$2"
  python mundo/motores.py arrancar grande > /dev/null
  de_vuelta
}
de_vuelta() {   # el gateway saca de la rotación al grande caído cooldown_time segundos: esperar a que vuelva a contestar él
  python - <<'EOF'
import sys, time; sys.path.insert(0, ".")
from mundo.comun import gw, maestra
t0 = time.monotonic()
while time.monotonic() - t0 < 120:
    st, _, h = gw("/v1/chat/completions", {"model": "chat-grande", "messages": [{"role": "user", "content": "Hola"}], "max_tokens": 2}, maestra())
    if h.get("x-litellm-model-id") == "grande":
        break
    time.sleep(5)
print(f"(el gateway le vuelve a mandar preguntas al grande a los {time.monotonic() - t0:.0f} s)")
EOF
}
gateway_env_de_vuelta() { cp "$SOL/gateway.env" gateway.env && python mundo/gateway.py arrancar; }
motor_local() { motores_env HOST 127.0.0.1 && reinicia grande chico; }
chico_8192() { motores_env CHICO_CONTEXTO 8192 && reinicia chico; }
sin_razonamiento() { motores_env GRANDE_RAZONAMIENTO off && reinicia grande; }

confirma_mapa() {
  grep -E "Failed to fetch|fetch attempt" .taller/gateway.log | cut -c1-230
  echo "--- el registro de Python de la zona:"; python mundo/red.py salidas
  local pid; pid=$(cat .taller/gateway.pid)
  echo "--- la pared, según el registro del sistema (el gateway es el pid $pid):"
  /usr/bin/log show --last 3m --style compact --predicate 'sender == "Sandbox" AND eventMessage CONTAINS "network-outbound"' | grep -F "($pid)" | cut -c1-170 | head -4
}
confirma_red() {
  lsof -nP -iTCP -sTCP:LISTEN | awk 'NR == 1 || $9 ~ /:(8101|8104)$/'
  local ip; ip=$(ipconfig getifaddr en0 || ipconfig getifaddr en1)
  echo "--- desde la dirección de la Mac en su red ($ip), sin gateway y sin clave de app:"
  curl -s -m 5 "http://$ip:8101/health"; echo
  curl -s -m 5 -o /dev/null -w "GET /v1/models: HTTP %{http_code}\n" "http://$ip:8101/v1/models"
}
confirma_maestra() {
  python pipeline/preguntar.py --persona ana.ruiz@marketplace.test "¿En qué horario atiende soporte por teléfono?" | tail -2
  local k; k=$(grep ^CLAVE rag.env | cut -d= -f2)
  echo "--- con la clave de rag.env, el registro de todo el gateway (/spend/logs/v2):"
  curl -s -o /dev/null -w "HTTP %{http_code}\n" "http://127.0.0.1:4000/spend/logs/v2?page_size=1&start_date=2026-01-01%2000:00:00&end_date=2030-01-01%2000:00:00" -H "Authorization: Bearer $k"
  echo "--- rag.env: CLAVE=${k:0:6}… · gateway.env: LITELLM_MASTER_KEY=$(grep ^LITELLM_MASTER_KEY gateway.env | cut -d= -f2 | cut -c1-6)…"
}
confirma_permiso() {
  python pipeline/claves.py --ver
  echo "--- con el motor grande caído:"
  sin_grande tomas.rey@marketplace.test "¿Qué fotos pido cuando un producto llegó dañado?"
  grep -iE "fallback|not allowed|key not allowed|team not allowed" .taller/gateway.log | tail -2 | cut -c1-230
}
confirma_contexto() {
  curl -s -H "Authorization: Bearer $MK" http://127.0.0.1:8104/props | python -c 'import json, sys; print("motor chico: n_ctx", json.load(sys.stdin)["default_generation_settings"]["n_ctx"])'
  local q; q=$(python - <<'EOF'
import json
f = max(json.load(open("resultados/medir.json"))["directo"], key=lambda x: x["tokens_prompt"])
g = {json.loads(l)["id"]: json.loads(l) for l in open("almacen/golden/golden-v2/preguntas.jsonl")}[f["id"]]
print(f["id"], f["tokens_prompt"], g["persona"], g["pregunta"], sep="|")
EOF
)
  IFS='|' read -r qid qtok qper qpre <<< "$q"
  echo "--- la pregunta de dev con el prompt más largo ($qid, $qtok tokens), con el motor grande caído:"
  sin_grande "$qper" "$qpre"
  echo "--- y una corta, también con el grande caído:"
  sin_grande ana.ruiz@marketplace.test "¿En qué horario atiende soporte por teléfono?"
}
confirma_razonamiento() {
  for q in "¿En qué horario atiende soporte por teléfono?" "¿Qué productos no se pueden devolver?"; do
    python pipeline/preguntar.py --persona ana.ruiz@marketplace.test "$q" | tail -3
  done
  python - <<'EOF'
import sys; sys.path.insert(0, "pipeline")
from llm import Cliente
c = Cliente(url="http://127.0.0.1:8101/v1", clave="dojo-motor-4e8a21", modelo="qwen3-1.7b")
r = c.chat([{"role": "user", "content": "¿Qué productos no se pueden devolver en una tienda en línea? Contesta en una frase."}], 256)
print(f"--- directo al motor: {r.tokens_salida} tokens de salida · fin={r.fin} · razonamiento de {len(r.razonamiento)} caracteres · respuesta de {len(r.texto)}: «{r.texto[:80]}»")
EOF
}

# probar.sh terminó con el esqueleto (reiniciar.py borró la base y rag.env): la solución de vuelta, sus resultados,
# los motores, el gateway (crea sus tablas otra vez), la clave «rag» y la API
for f in gateway.env gateway.yaml pipeline/claves.py pipeline/despacho.py pipeline/medir.py pipeline/inventario.py pipeline/respaldo.py; do cp "$SOL/$f" "$f"; done
cp -R "$(ls -d .respaldo/tuyo-* | tail -1)/resultados" resultados
python mundo/motores.py arrancar > /dev/null
python mundo/gateway.py arrancar
python pipeline/claves.py > /dev/null
python mundo/api.py arrancar
python pipeline/inventario.py > /dev/null     # el inventario de esta vuelta (el de probar.sh era de otra base)
paso "sano" python verificar.py

for f in mapa-de-precios:confirma_mapa:gateway_env_de_vuelta motor-a-la-red:confirma_red:motor_local \
         app-con-la-maestra:confirma_maestra:"python pipeline/claves.py" respaldo-sin-permiso:confirma_permiso:"python pipeline/claves.py" \
         contexto-del-respaldo:confirma_contexto:chico_8192 razonamiento-prendido:confirma_razonamiento:sin_razonamiento; do
  IFS=':' read -r falla confirma arreglo <<< "$f"
  paso "$falla romper" python romper.py --mostrar --falla "$falla"
  paso "$falla verificar" python verificar.py
  paso "$falla confirma" "$confirma"
  paso "$falla arreglo" $arreglo
  paso "$falla cerrar" python romper.py --verificar
done

# una escondida, deshecha sin arreglarla
paso "escondida romper" python romper.py --falla respaldo-sin-permiso
paso "escondida restaurar" python romper.py --restaurar
paso "final" python verificar.py
python mundo/api.py parar > /dev/null
python mundo/gateway.py parar > /dev/null
python mundo/motores.py parar > /dev/null
