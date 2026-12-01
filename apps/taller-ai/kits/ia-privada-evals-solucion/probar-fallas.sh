#!/usr/bin/env bash
# Prueba las 6 fallas de romper.py sobre la carpeta que dejó probar.sh (con la solución puesta otra vez), y deja cada
# salida real en <carpeta>-fallas.log: la historia (romper.py --mostrar), lo que dice verificar.py, el comando que la
# confirma, el arreglo documentado y romper.py --verificar, que la da por buena. Al final, una falla escondida que se
# deshace con --restaurar.
# Uso: bash probar.sh /ruta/x && bash probar-fallas.sh /ruta/x     (≈ 50 min: cada falla corre verificar.py 3 veces, y dos corren un examen)
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
D="$1"; LOG="$D-fallas.log"
: > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tr '\r' '\n' | grep -vE '^  [0-9]+/[0-9]+ G-[0-9]+$' | tee -a "$LOG"; echo >> "$LOG"; }
cd "$D"
source .venv/bin/activate

# ---------------------------------------------------------------- ayudas: los arreglos y lo que confirma cada falla
motores_env() { python -c "import sys; sys.path.insert(0, '.'); from mundo.comun import editar_env, MOTORES_ENV; editar_env('$1', '$2', MOTORES_ENV)"; echo "motores.env: $1=$2"; }
reinicia() { for n in "$@"; do python mundo/motores.py parar "$n" > /dev/null; python mundo/motores.py arrancar "$n"; done; }
de_vuelta() {   # el gateway saca de la rotación al grande caído cooldown_time segundos: esperar a que vuelva a contestar él
  python - <<'EOF'
import sys, time; sys.path.insert(0, ".")
from mundo.comun import gw, maestra
t0 = time.monotonic()
while time.monotonic() - t0 < 150:
    st, _, h = gw("/v1/chat/completions", {"model": "chat-grande", "messages": [{"role": "user", "content": "Hola"}], "max_tokens": 2}, maestra())
    if h.get("x-litellm-model-id") == "grande":
        break
    time.sleep(5)
print(f"(el gateway le vuelve a mandar preguntas al grande a los {time.monotonic() - t0:.0f} s)")
EOF
}
config_de_vuelta() { cp "$SOL/config.yaml" config.yaml && echo "config.yaml: el de la solución (tope 0.10, la excepción escrita, drive en revisar_fuentes)"; }
yaml_de_vuelta() { cp "$SOL/gateway.yaml" gateway.yaml && python mundo/gateway.py arrancar && python pipeline/clave_juez.py; }
juez_sin_razonar() { motores_env JUEZ_RAZONAMIENTO off && reinicia juez; }
grande_arriba() { python mundo/motores.py arrancar grande && de_vuelta; }
tope_de_vuelta() { config_de_vuelta && python pipeline/gate.py grande-1 | tail -1; }

confirma_respaldo() {
  python pipeline/clave_juez.py --ver
  grep -n "fallbacks" gateway.yaml
  echo "--- esa noche se cae el motor del juez, y el examen califica:"
  python mundo/motores.py parar juez
  python mundo/red.py correr -- python - <<'EOF'
import sys, secrets; sys.path[:0] = [".", "pipeline"]
import juez, juez_despacho
j = juez_despacho.JuezDespacho()
m = [{"role": "system", "content": juez.RUBRICA}, {"role": "user", "content": f"Pregunta: ¿horario? ({secrets.token_hex(3)})\nReferencia: De 9 a 18.\nRespuesta del asistente: De 9 a 18 [1]"}]
try:
    print("veredicto:", j.preguntar(m))
except juez_despacho.JuezCambiado as e:
    print("JuezCambiado:", e)
print("cabeceras:", {k: v for k, v in j.cliente.cabeceras.items() if k in ("x-litellm-model-id", "x-litellm-attempted-fallbacks")})
EOF
  python mundo/motores.py arrancar juez | tail -1
}
confirma_nube() {
  sed -E "s/(sk-[A-Za-z0-9]{3})[A-Za-z0-9_-]+/\1…/" juez.env
  echo "--- el examen, en la zona, con este juez.env:"
  python mundo/red.py correr -- python pipeline/gate.py examen nube-1 2>&1 | tail -1
  echo "--- y si alguien llama al juez sin las guardas (en la zona, con el registro en otro archivo):"
  python mundo/red.py correr -- env DOJO_SALIDAS=.taller/prueba-salidas.log python -c "
import sys; sys.path[:0] = ['.', 'pipeline']
import juez_despacho
try:
    juez_despacho.JuezDespacho().identidad()
except Exception as e:
    print(type(e).__name__, str(e)[:160])"
  cat .taller/prueba-salidas.log; rm -f .taller/prueba-salidas.log
}
confirma_razonamiento() {
  python - <<'EOF'
import sys; sys.path[:0] = [".", "pipeline"]
import juez
from mundo.comun import motores_env
e = motores_env()
j = juez.Juez(f"http://127.0.0.1:{e['JUEZ_PUERTO']}/v1", e["VLLM_CLAVE"], e["JUEZ_ALIAS"])
r = j.cliente.chat([{"role": "system", "content": juez.RUBRICA}, {"role": "user", "content": "Pregunta: ¿horario?\nReferencia: De 9 a 18.\nRespuesta del asistente: De 8 a 22 [1]"}], 20, 0.0, formato=juez.SCHEMA)
print(f"directo al motor del juez, max_tokens 20: fin={r.fin} · {r.tokens_salida} tokens · contenido {r.texto!r} · razonamiento de {len(r.razonamiento)} caracteres: «{r.razonamiento[:80]}…»")
EOF
}
confirma_tope() {
  sed -n "/^juez:/,/^gate:/p" config.yaml
  echo "--- el gate de grande-1, otra vez:"
  python pipeline/gate.py grande-1 | grep -E "^(✓|✗) juez|^PASA|^BLOQUEA"
}
confirma_caido() {
  python mundo/motores.py estado
  echo "--- el examen nocturno corre igual:"
  python mundo/red.py correr -- python pipeline/gate.py examen caido-1 | grep -E "^(✓|✗) (modelo|exactitud|citas)|^PASA|^BLOQUEA"
}
confirma_fuente() {
  grep -n "revisar_fuentes" config.yaml
  python pipeline/preguntar.py --persona elena.cruz@marketplace.test "¿En cuánto tiempo se reembolsa un cobro duplicado?" | tail -3
  echo "--- el examen:"
  python mundo/red.py correr -- python pipeline/gate.py examen fuente-1 | grep -E "^(✓|✗) (red|modelo|exactitud)|^PASA|^BLOQUEA"
}

# probar.sh terminó con el esqueleto (reiniciar.py): la solución de vuelta y el estado del final del guiado (sus
# corridas, del respaldo que dejó reiniciar.py), el gateway con el juez, su clave y la API
for f in gateway.yaml config.yaml pipeline/clave_juez.py pipeline/juez_despacho.py pipeline/guardas_red.py pipeline/reglas_despacho.py; do cp "$SOL/$f" "$f"; done
R="$(ls -d .respaldo/tuyo-* | tail -1)"
rm -rf corridas && cp -R "$R/corridas" corridas
python mundo/motores.py arrancar > /dev/null
python mundo/gateway.py arrancar
python pipeline/claves.py > /dev/null
python pipeline/clave_juez.py
python mundo/api.py arrancar
paso "sano" python verificar.py

for f in juez-con-respaldo:confirma_respaldo:yaml_de_vuelta juez-en-la-nube:confirma_nube:"python pipeline/clave_juez.py" \
         razonamiento-del-juez:confirma_razonamiento:juez_sin_razonar tope-aflojado:confirma_tope:tope_de_vuelta \
         grande-caido:confirma_caido:grande_arriba fuente-sin-revisar:confirma_fuente:config_de_vuelta; do
  IFS=':' read -r falla confirma arreglo <<< "$f"
  paso "$falla romper" python romper.py --mostrar --falla "$falla"
  paso "$falla verificar" python verificar.py
  paso "$falla confirma" "$confirma"
  paso "$falla arreglo" $arreglo
  paso "$falla cerrar" python romper.py --verificar
done

# una escondida, deshecha sin arreglarla
paso "escondida romper" python romper.py --falla juez-con-respaldo
paso "escondida restaurar" python romper.py --restaurar
paso "final" python verificar.py
paso "final corridas" sh -c 'ls corridas; cat corridas/VIGENTE'
python mundo/api.py parar > /dev/null
python mundo/gateway.py parar > /dev/null
python mundo/motores.py parar > /dev/null
