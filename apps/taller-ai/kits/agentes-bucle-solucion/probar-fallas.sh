#!/usr/bin/env bash
# Prueba las 6 fallas sobre la carpeta que dejó probar.sh: vuelve a poner la solución (probar.sh termina con el
# esqueleto de la ronda Construir solo), arranca el 4B, y cada falla se mete con romper.py, se ve qué check la detecta
# y qué ve la persona, se cierra con su arreglo documentado y romper.py --verificar la da por buena. Al final, una con
# --restaurar. Deja cada salida real en <carpeta>-fallas.log.     Uso: bash probar.sh /ruta/x && bash probar-fallas.sh /ruta/x
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
D="$1"; LOG="$D-fallas.log"; : > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
env_() { python3 -c "import sys; sys.path.insert(0, '.'); from mundo.comun import editar_env, ENV, AGENTE_ENV; editar_env('$1', '$2', ${3:-ENV}); print('${4:-servidor.env}: $1=$2')"; }
servir() { python3 - "$@" <<'Y'
import sys
viejo, nuevo = sys.argv[1:]
s = open("servir.sh").read()
s2 = s.replace(viejo, nuevo, 1)
assert s2 != s, viejo
open("servir.sh", "w").write(s2)
print(f"servir.sh: «{viejo.strip()}» → «{nuevo.strip()}»")
Y
}
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1
cp "$SOL/agente.env" .; cp "$SOL"/pipeline/*.py pipeline/
python3 mundo/servidor.py arrancar 4b > /dev/null
paso "f0 sano" python3 verificar.py

# 1 · sin --reasoning: el modelo vuelve a pensar
paso "raz romper" python3 romper.py --mostrar --falla razonamiento-prendido
paso "raz verificar" python3 verificar.py servidor real
paso "raz turno" python3 pipeline/turno.py --temp 0 "¿Qué trae mi pedido A-1003?"
pasoh "raz crudo" <<'EOF'
curl -s http://127.0.0.1:9941/v1/chat/completions \
  -H "Authorization: Bearer dojo-agente-5c1e" -H "Content-Type: application/json" \
  -d @.taller/cuerpo.json \
  | python3 -c "
import json, sys
r = json.load(sys.stdin); m = r['choices'][0]['message']
print('reasoning_content:', repr((m.get('reasoning_content') or '')[:300]), '…')
print('tool_calls:', [t['function'] for t in m.get('tool_calls') or []])
print('usage:', r['usage'])"
EOF
paso "raz servir" sh -c 'grep -E "^exec|^  " servir.sh'
paso "raz arreglo" sh -c "$(declare -f servir); servir ' --api-key' ' --reasoning \"\$RAZONAMIENTO\" --api-key' && python3 mundo/servidor.py arrancar"
paso "raz cerrar" python3 romper.py --verificar

# 2 · --no-jinja: sin plantilla, sin tools
paso "jin romper" python3 romper.py --mostrar --falla sin-jinja
paso "jin verificar" python3 verificar.py servidor a-mano real
paso "jin turno" python3 pipeline/turno.py --temp 0 "¿Qué trae mi pedido A-1003?"
pasoh "jin crudo" <<'EOF'
curl -s -w "\n[HTTP %{http_code}]\n" http://127.0.0.1:9941/v1/chat/completions \
  -H "Authorization: Bearer dojo-agente-5c1e" -H "Content-Type: application/json" \
  -d @.taller/cuerpo.json
EOF
paso "jin a mano" python3 pipeline/turno.py --a-mano --temp 0 "¿Qué trae mi pedido A-1003?"
paso "jin arreglo" sh -c "$(declare -f servir); servir '--no-jinja' '--jinja' && python3 mundo/servidor.py arrancar"
paso "jin cerrar" python3 romper.py --verificar

# 3 · MAX_TOKENS=20: la tool call se corta a la mitad
paso "max romper" python3 romper.py --mostrar --falla max-tokens-bajo
paso "max verificar" python3 verificar.py real
paso "max turno" python3 pipeline/turno.py --temp 0 "¿Qué trae mi pedido A-1003?"
paso "max hola" python3 pipeline/turno.py --temp 0 "Hola, buenas tardes."
paso "max arreglo" sh -c "$(declare -f env_); env_ MAX_TOKENS 512 AGENTE_ENV agente.env"
paso "max cerrar" python3 romper.py --verificar

# 4 · TOPE_PASOS=500
paso "tope romper" python3 romper.py --mostrar --falla sin-tope
paso "tope verificar" python3 verificar.py tope
paso "tope turno" python3 pipeline/turno.py --guion mundo/guiones/05-ciclo.json
paso "tope arreglo" sh -c "$(declare -f env_); env_ TOPE_PASOS 6 AGENTE_ENV agente.env"
paso "tope cerrar" python3 romper.py --verificar

# 5 · TOOL_CHOICE=required: obligado a llamar en cada vuelta
paso "req romper" python3 romper.py --mostrar --falla tool-choice-required
paso "req verificar" python3 verificar.py real
paso "req hola" python3 pipeline/turno.py --temp 0 "Hola, buenas tardes."
paso "req pedido" python3 pipeline/turno.py --temp 0 "¿Qué trae mi pedido A-1003?"
paso "req arreglo" sh -c "$(declare -f env_); env_ TOOL_CHOICE auto AGENTE_ENV agente.env"
paso "req cerrar" python3 romper.py --verificar

# 6 · CONTEXTO=768: la primera llamada cabe, la segunda no
paso "ctx romper" python3 romper.py --mostrar --falla contexto-chico
paso "ctx verificar" python3 verificar.py servidor real
paso "ctx turno" python3 pipeline/turno.py --temp 0 "¿Qué trae mi pedido A-1003?"
paso "ctx turno 3" python3 pipeline/turno.py --temp 0 --cliente cli-02 "¿Qué artículos traía mi pedido A-1015?"
paso "ctx log" sh -c 'grep -E "n_ctx_slot|exceed|exceeds" .taller/servidor.log | sed -E "s/^[0-9.]+ [A-Z] +//" | head -4'
paso "ctx arreglo" sh -c "$(declare -f env_); env_ CONTEXTO 8192 && python3 mundo/servidor.py arrancar"
paso "ctx cerrar" python3 romper.py --verificar

# restaurar
paso "rest romper" python3 romper.py
paso "rest restaurar" python3 romper.py --restaurar
paso "rest sano" python3 verificar.py
python3 mundo/servidor.py parar > /dev/null
