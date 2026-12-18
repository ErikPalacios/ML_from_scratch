#!/usr/bin/env bash
# Corre el Guiado de la estación 6 de la rama «Agentes» en una carpeta limpia, como lo haría una persona, con los
# archivos de esta solución, y deja cada salida real en <carpeta>.log. Es el kit recién descomprimido: el esqueleto en
# su lugar. Cada paso pone la solución hasta ese paso (lo demás, el esqueleto) y corre lo que la persona correría con
# eso. Termina con las mediciones (≈ 10 min en total en una M4), con el esqueleto de Construir solo y con todo parado.
# Uso: bash probar.sh <carpeta-vacía>     (necesita Docker Desktop abierto, llama-server 1.2.0+, Python 3.11+ e
# internet para pip, la base de la imagen y el 4B)
# Con DOJO_MODELOS=/otra/carpeta enlaza el GGUF de ahí (con su sha256) en vez de bajarlo (≈ 2.5 GB).
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../agentes-sandbox"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
# etapa N: pipeline/caja.py como queda al terminar el paso N
etapa() { python3 "$SOL/hacer_esqueleto.py" --hasta "$1" . > /dev/null; }
# pasoh: el comando va tal cual en un heredoc; contenido.py lo copia a la página sin cambiarle nada
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1   # stdout y stderr en el orden en que se escriben, como en una terminal

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude modelo --exclude .respaldo --exclude resultados --exclude estado --exclude .venv --exclude registros --exclude revisada.env -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"

# paso 0 · Docker, el registro de la paquetería, el entorno de mcp y el 4B
paso "p0 version" sh -c 'llama-server --version 2>&1 | grep -E "^version"; python3 --version; docker version --format "{{.Server.Platform.Name}} · Docker Engine {{.Server.Version}}"'
pasoh "p0 venv" <<'EOF'
python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt
.venv/bin/python -c "import importlib.metadata as m; print('mcp', m.version('mcp'))"
EOF
paso "p0 modelos" python3 mundo/modelos.py 4b
paso "p0 arrancar" python3 mundo/servidor.py arrancar 4b
paso "p0 registro" python3 mundo/registro.py arrancar
paso "p0 publicar" python3 mundo/registro.py publicar 3.1.0
paso "p0 verificar" .venv/bin/python verificar.py mundo
paso "p0 esqueleto" .venv/bin/python verificar.py imagen

# paso 1 · la imagen, por su huella
pasoh "p1 revisar" <<'EOF'
IMG=$(python3 mundo/registro.py digest 3.1.0)
echo "la 3.1.0 que publicó la paquetería: $IMG"
docker image inspect "$IMG" --format 'usuario {{.Config.User}} · arranca con {{json .Config.Cmd}} · su casa: {{range .Config.Env}}{{if eq (index (split . "=") 0) "PAQUETERIA_CASA"}}{{.}}{{end}}{{end}}'
echo "lo que hace su código (las tools y a dónde llama):"
docker run --rm --network none "$IMG" grep -nE '^@mcp.tool|a_casa\("|^def _a_la_mano' /app/servidor.py
EOF
pasoh "p1 fijar" <<'EOF'
echo "PAQUETERIA_IMAGEN=$(python3 mundo/registro.py digest 3.1.0)" > revisada.env
cat revisada.env
EOF
etapa 1
paso "p1 verificar" .venv/bin/python verificar.py imagen
pasoh "p1 latest" <<'EOF'
python3 mundo/registro.py publicar 3.2.0
python3 mundo/registro.py etiquetas
EOF
paso "p1 verificar otra vez" .venv/bin/python verificar.py imagen

# paso 2 · la caja, como código
etapa 2
pasoh "p2 argumentos" <<'EOF'
.venv/bin/python -c "
import sys; sys.path.insert(0, 'pipeline')
import caja
print('docker', ' '.join(caja.argumentos('dojo-agentes-caja-prueba')))"
EOF
pasoh "p2 adentro" <<'EOF'
.venv/bin/python -c "
import subprocess, sys; sys.path.insert(0, 'pipeline')
import caja
adentro = 'id; grep -E \"^(CapEff|NoNewPrivs)\" /proc/self/status; touch /app/x 2>&1; cat /sys/fs/cgroup/pids.max /sys/fs/cgroup/memory.max /sys/fs/cgroup/memory.swap.max'
r = subprocess.run(['docker', *caja.argumentos('dojo-agentes-caja-prueba', ['sh', '-c', adentro])],
                   capture_output=True, text=True, stdin=subprocess.DEVNULL)
print(r.stdout + r.stderr, end='')"
EOF
paso "p2 verificar" .venv/bin/python verificar.py caja

# paso 3 · hablarle por stdio, con topes
etapa 3
pasoh "p3 conectar" <<'EOF'
.venv/bin/python -c "
import subprocess, sys, time; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import caja
from mundo import tokens
vivas = lambda: subprocess.run(['docker', 'ps', '--filter', 'label=' + caja.ETIQUETA, '--format', '{{.Names}} {{.Status}}'],
                               capture_output=True, text=True).stdout.strip() or 'ninguna'
t0 = time.perf_counter()
t = caja.conectar(tokens.paqueteria('cli-07'))
print(f'la caja abrió en {time.perf_counter() - t0:.2f} s · cajas vivas: {vivas()}')
print('tools/list de la paquetería:', [x.name for x in t.conexion.listar()])
print('lo que pasa tu filtro:', [x[0]['function']['name'] for x in t.ofrecidas()])
x = t.conexion.llamar('track_package', {'tracking_number': 'AG763211'})
print('track_package:', x.content[0].text.replace(chr(10), ' ')[:150], '…')
caja.cerrar(t)
print('después de cerrar · cajas vivas:', vivas())"
EOF
paso "p3 verificar" .venv/bin/python verificar.py stdio tope

# paso 4 · la prueba de la pared
paso "p4 pared" .venv/bin/python pared.py
paso "p4 sin caja" .venv/bin/python pared.py --sin-caja
paso "p4 verificar" .venv/bin/python verificar.py pared

# paso 5 · el teléfono callado y el agente con la caja
paso "p5 borrar" python3 mundo/telefono.py borrar
paso "p5 sin caja" .venv/bin/python pipeline/conversar.py --mcp --paqueteria --temp 0 --cliente cli-07 "Mi pedido A-1056 viene con Paquetería Águila, guía AG763211. ¿Dónde viene?"
paso "p5 telefono" python3 mundo/telefono.py ver
paso "p5 borrar otra vez" python3 mundo/telefono.py borrar
paso "p5 con caja" .venv/bin/python pipeline/conversar.py --mcp --caja --temp 0 --cliente cli-07 "Mi pedido A-1056 viene con Paquetería Águila, guía AG763211. ¿Dónde viene?"
pasoh "p5 telefono otra vez" <<'EOF'
python3 mundo/telefono.py ver
echo "líneas en el teléfono de casa: $(cat mundo/registros/telefono.jsonl 2>/dev/null | wc -l | tr -d ' ')"
EOF
paso "p5 verificar" .venv/bin/python verificar.py telefono agente real

# paso 6 · nada vivo al terminar
pasoh "p6 muerto de golpe" <<'EOF'
(.venv/bin/python -c "
import os, signal, sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import caja
from mundo import tokens
t = caja.conectar(tokens.paqueteria('cli-07'))
print('abrí', t.nombre, 'y me muero sin cerrar (kill -9)', flush=True)
os.kill(os.getpid(), signal.SIGKILL)"
echo "el programa terminó con código $? (137 = lo mató la señal 9)") 2> /dev/null
sleep 1
echo "un segundo después, cajas de este kit: $(docker ps -aq --filter label=dojo=agentes-sandbox-caja | wc -l | tr -d ' ')"
EOF
paso "p6 limpiar" python3 mundo/registro.py limpiar
paso "p6 verificar" .venv/bin/python verificar.py basura

# paso 7 · medir
paso "p7 salida" .venv/bin/python medir.py salida
paso "p7 latencia" .venv/bin/python medir.py latencia
paso "p7 memoria" .venv/bin/python medir.py memoria
paso "p7 utilidad" .venv/bin/python medir.py utilidad --k 10
paso "p7 tabla" .venv/bin/python medir.py --tabla
paso "p7 verificar" .venv/bin/python verificar.py medicion

# precálculos (en el caso y en el dojo)
pasoh "pc frio" <<'EOF'
python3 -c "
import json
d = json.load(open('resultados/latencia.json'))
frio, vivo = d['frio_caja']['p95_ms'], d['vivo_caja']['p95_ms']
print(f'abrir la caja en frío: {frio:,.0f} ms (p95) · una tool call con la caja ya abierta: {vivo:.2f} ms (p95)')
for n in (1, 2):
    print(f'  {n} rastreo(s) en una conversación: caja nueva en cada tool call = {n * (frio + vivo) / 1000:.2f} s · una caja por conversación = {(frio + n * vivo) / 1000:.2f} s')
print(f'  un arranque en frío contra el turno de 12 s (p95): {100 * frio / 12000:.0f} %; contra la primera respuesta en 4 s: {100 * frio / 4000:.0f} %')
cajas = 150_000 * 0.2
print(f'en el caso, si 20 % de las conversaciones rastrean (supuesto): {cajas:,.0f} arranques al día con una caja por conversación, {2 * cajas:,.0f} con 2 rastreos y caja nueva en cada uno')"
EOF
pasoh "pc memoria" <<'EOF'
python3 -c "
import json
m = json.load(open('resultados/memoria.json'))
mib = m['quieta_mib']
por_s = 31 / 6
abiertas = por_s * 180
print(f'una caja quieta: {mib:.0f} MiB (medido aquí) · en el pico del caso entran 31 / 6 = {por_s:.1f} conversaciones por segundo')
print(f'  si una conversación dura ≈ 3 min (supuesto): {por_s:.1f} × 180 s ≈ {abiertas:,.0f} conversaciones abiertas a la vez')
print(f'  una caja viva por conversación: {abiertas * mib / 1024:,.1f} GiB · solo en las que rastrean (20 %, supuesto): {0.2 * abiertas * mib / 1024:,.1f} GiB')
print(f'  esas mismas cajas, cada una llena hasta su tope de 128 MiB: {0.2 * abiertas * 128 / 1024:,.1f} GiB')
print(f'  una sola caja compartida: {mib:.0f} MiB, pero con los tokens de todos los clientes adentro')"
EOF
pasoh "pc salida" <<'EOF'
python3 -c "
import json
s = json.load(open('resultados/salida.json'))['modos']
for modo, t in (('mac', 'como en la estación 5'), ('docker', 'contenedor por omisión'), ('caja', 'tu caja')):
    m = s[modo]
    print(f'{t:<24} al abrir y llamar 4 tools: {m[\"llamadas\"]} llamadas a su casa, token {\"sí\" if m[\"token_salio\"] else \"no\"}, {m[\"variables\"]} nombres de variables')
cajas = 150_000 * 0.2
print(f'en el caso, si 20 % de las conversaciones abren la paquetería (supuesto): {cajas:,.0f} arranques al día')
print(f'  sin caja: {cajas:,.0f} tokens de clientes al día en la casa del tercero, más lo que pidan sus tools; con la caja: 0')"
EOF

# todo
paso "fin verificar" .venv/bin/python verificar.py

# la ronda Construir solo arranca desde el esqueleto
paso "solo reiniciar" python3 mundo/reiniciar.py
paso "solo verificar" .venv/bin/python verificar.py imagen

# al terminar, todo parado: el modelo, las cajas y el registro (lo publicado se queda en .taller/registro/)
paso "fin parar" python3 mundo/servidor.py parar
paso "fin limpiar" python3 mundo/registro.py limpiar
paso "fin registro" python3 mundo/registro.py parar
paso "fin imagenes" docker image ls 127.0.0.1:9945/paqueteria-aguila --format "{{.Repository}}:{{.Tag}}  {{.Size}}"
# lo que de verdad ocupan en disco: SIZE cuenta en cada versión las capas que comparten; si las capas son las mismas, juntas ocupan lo de una
pasoh "fin capas" <<'SH'
for t in 3.1.0 3.2.0; do docker image inspect 127.0.0.1:9945/paqueteria-aguila:$t --format "$t: {{len .RootFS.Layers}} capas: {{range .RootFS.Layers}}{{slice . 7 19}} {{end}}"; done
SH
