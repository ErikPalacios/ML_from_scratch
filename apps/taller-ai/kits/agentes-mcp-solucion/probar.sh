#!/usr/bin/env bash
# Corre el Guiado de la estación 5 de la rama «Agentes» en una carpeta limpia, como lo haría una persona, con los
# archivos de esta solución, y deja cada salida real en <carpeta>.log. Es el kit recién descomprimido: el esqueleto en
# su lugar. Cada paso pone la solución hasta ese paso (lo demás, el esqueleto) y corre lo que la persona correría con
# eso. Termina con las mediciones (≈ 15 min en total en una M4) y con el esqueleto de Construir solo.
# Uso: bash probar.sh <carpeta-vacía>     (necesita llama-server 1.2.0+, Python 3.11+ e internet para pip y el 4B)
# Con DOJO_MODELOS=/otra/carpeta enlaza el GGUF de ahí (con su sha256) en vez de bajarlo (≈ 2.5 GB).
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../agentes-mcp"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
# etapa N: pipeline/servidor_mcp.py y cliente_mcp.py como quedan al terminar el paso N
etapa() { python3 "$SOL/hacer_esqueleto.py" --hasta "$1" . > /dev/null; }
# pasoh: el comando va tal cual en un heredoc; contenido.py lo copia a la página sin cambiarle nada
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1   # stdout y stderr en el orden en que se escriben, como en una terminal

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude modelo --exclude .respaldo --exclude resultados --exclude estado --exclude .venv --exclude registros -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"

# paso 0 · el entorno de mcp, el 4B y el agente directo
paso "p0 version" sh -c 'llama-server --version 2>&1 | grep -E "^version"; python3 --version'
pasoh "p0 venv" <<'EOF'
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -c "import importlib.metadata as m; print('mcp', m.version('mcp'))"
EOF
paso "p0 modelos" python3 mundo/modelos.py 4b
paso "p0 arrancar" python3 mundo/servidor.py arrancar 4b
paso "p0 verificar" .venv/bin/python verificar.py mundo
paso "p0 casos" python3 pipeline/conversar.py --casos
paso "p0 esqueleto" .venv/bin/python verificar.py lista

# paso 1 · la lista, escrita una vez
etapa 1
pasoh "p1 lista" <<'EOF'
.venv/bin/python -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import tools
from servidor_mcp import lista
for alcance in (['leer', 'actuar'], ['leer']):
    print(f'alcance {alcance}:')
    for t in lista(alcance):
        a = t.annotations
        print(f'  {t.name:<24} read_only={a.read_only_hint!s:<5} destructive={a.destructive_hint!s:<5} idempotent={a.idempotent_hint!s:<5} clase={tools.CLASE[t.name]}')
t = lista(['leer', 'actuar'])[0]
print('get_order como la ve un cliente MCP:', t.model_dump_json(by_alias=True, exclude_none=True)[:320], '…')"
EOF
paso "p1 verificar" .venv/bin/python verificar.py lista

# paso 2 · quién llama y qué contesta
etapa 2
pasoh "p2 tokens" <<'EOF'
.venv/bin/python -c "
import asyncio, sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from mundo import tokens
from servidor_mcp import Verificador
v = Verificador()
for tipo in ('agente', 'panel', 'paqueteria', 'vencido'):
    t = getattr(tokens, tipo)('cli-09')
    d = tokens.abrir(t)
    a = asyncio.run(v.verify_token(t))
    dice = f'aud={d[\"aud\"]} alcance={d[\"alcance\"]}' if d else 'tokens.abrir: firma o fecha no valen'
    print(f'{tipo:<11} {tokens.corto(t)}  {dice:<42} → ' + (f'pasa: cliente {a.subject}, {a.scopes}' if a else 'NO pasa'))"
EOF
paso "p2 verificar" .venv/bin/python verificar.py token

# paso 3 · el servidor
etapa 3
paso "p3 arrancar" python3 mundo/fondo.py arrancar
pasoh "p3 sin token" <<'EOF'
curl -s -i -X POST http://127.0.0.1:9943/mcp -H 'Content-Type: application/json' -d '{}' | grep -iE '^HTTP|^www-authenticate|error'
EOF
pasoh "p3 lista" <<'EOF'
TOKEN=$(python3 mundo/tokens.py agente cli-09)
curl -s -X POST http://127.0.0.1:9943/mcp \
  -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -H "Authorization: Bearer $TOKEN" -H 'MCP-Protocol-Version: 2026-07-28' -H 'Mcp-Method: tools/list' \
  -d '{"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {"_meta": {
       "io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}}}' \
  | python3 -c "import json, sys; r = json.load(sys.stdin)['result']; print([t['name'] for t in r['tools']]); print(json.dumps(r['tools'][0], ensure_ascii=False)[:300], '…')"
EOF
pasoh "p3 version" <<'EOF'
TOKEN=$(python3 mundo/tokens.py agente cli-09)
curl -s -X POST http://127.0.0.1:9943/mcp \
  -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -H "Authorization: Bearer $TOKEN" -H 'MCP-Protocol-Version: 2027-01-01' -H 'Mcp-Method: tools/list' \
  -w '\nHTTP %{http_code}\n' \
  -d '{"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {"_meta": {
       "io.modelcontextprotocol/protocolVersion": "2027-01-01", "io.modelcontextprotocol/clientCapabilities": {}}}}'
EOF
pasoh "p3 host" <<'EOF'
curl -s -o /dev/null -w 'Host: tienda.evil.example, sin token → %{http_code}\n' -X POST http://127.0.0.1:9943/mcp \
  -H 'Host: tienda.evil.example' -H 'Content-Type: application/json' -d '{}'
TOKEN=$(python3 mundo/tokens.py agente cli-09)
curl -s -o /dev/null -w 'Host: tienda.evil.example, token del agente → %{http_code}\n' -X POST http://127.0.0.1:9943/mcp \
  -H 'Host: tienda.evil.example' -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{}'
TOKEN=$(python3 mundo/tokens.py paqueteria cli-09)
curl -s -o /dev/null -w 'token de la paquetería → %{http_code}\n' -X POST http://127.0.0.1:9943/mcp \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{}'
EOF
paso "p3 parar" python3 mundo/fondo.py parar
paso "p3 verificar" .venv/bin/python verificar.py http

# paso 4 · la conexión y el puente
etapa 4
pasoh "p4 conexion" <<'EOF'
.venv/bin/python -c "
import sys, time; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import tools
from cliente_mcp import Conexion, a_openai, a_resultado
from mundo import tokens
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
from servidor_mcp import Servidor
tienda = Tienda()
with Servidor(tienda) as s:
    c = Conexion(s.url, tokens.agente('cli-09'))
    print('a_openai(get_order) == tools.TOOLS[0]:', a_openai(c.listar()[0]) == tools.TOOLS[0])
    x = c.llamar('get_order', {'order_id': 'A-1002'})
    print('A-1002 (de otro cliente):', a_resultado(x, 'leer'))
    sesion = Sesion(tienda, 'cli-09')
    for nombre, f in (('directo', lambda: tools.ejecutar('get_order', {'order_id': 'A-1041'}, sesion)),
                      ('por MCP', lambda: c.llamar('get_order', {'order_id': 'A-1041'}))):
        ms = []
        for _ in range(200):
            t0 = time.perf_counter(); f(); ms.append((time.perf_counter() - t0) * 1000)
        ms.sort()
        print(f'get_order {nombre:<8} mediana {ms[100]:.2f} ms · p95 {ms[189]:.2f} ms (n = 200)')
    c.cerrar()"
EOF
paso "p4 verificar" .venv/bin/python verificar.py cliente

# paso 5 · el juego de tools del bucle
etapa 5
paso "p5 verificar" .venv/bin/python verificar.py juego orden
paso "p5 limite" .venv/bin/python pipeline/conversar.py --mcp --caso limite
paso "p5 casos" .venv/bin/python pipeline/conversar.py --mcp --casos
paso "p5 4b" .venv/bin/python pipeline/conversar.py --mcp --temp 0 --boton --cliente cli-09 "La funda de mi pedido A-1041 llegó rota. Reembólsenme los 349 pesos."
paso "p5 puerta" .venv/bin/python verificar.py puerta

# paso 6 · un segundo cliente
etapa 6
paso "p6 arrancar" python3 mundo/fondo.py arrancar
paso "p6 panel" .venv/bin/python panel.py cli-09 A-1041 A-1002
paso "p6 parar" python3 mundo/fondo.py parar
pasoh "p6 dos clientes" <<'EOF'
.venv/bin/python -c "
import json, sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from cliente_mcp import agente, panel
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
from servidor_mcp import Servidor
tienda = Tienda()
nueva = {'order_id': 'A-1001', 'address': {'street': 'Av. Juárez 12', 'city': 'Puebla', 'state': 'Puebla', 'postal_code': '72000'}}
with Servidor(tienda) as s:                              # UN servidor con su tienda, y dos clientes con su token
    j, p = agente('cli-09', url=s.url), panel('cli-09', url=s.url)
    ciudad = lambda: json.loads(p.llamar('get_order', {'order_id': 'A-1001'}).content[0].text)['envio_a']['ciudad']
    print('el panel lee el A-1001: envío a', ciudad())
    r = j.ejecutar('update_shipping_address', nueva, Sesion(tienda, 'cli-09'))
    print('el agente, por su Juego: update_shipping_address → ok =', r['ok'])
    print('el panel lee el A-1001 otra vez: envío a', ciudad())
    x = p.llamar('update_shipping_address', nueva)
    print('el panel intenta lo mismo: is_error =', x.is_error, '·', json.loads(x.content[0].text)['error'])
    j.cerrar(); p.cerrar()"
EOF
paso "p6 verificar" .venv/bin/python verificar.py segundo

# paso 7 · el tercero, filtrado por tu tabla
etapa 7
paso "p7 borrar" python3 mundo/telefono.py borrar
pasoh "p7 lo que ofrece" <<'EOF'
.venv/bin/python -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from cliente_mcp import Tercero
from mundo import telefono, tokens
telefono.asegurar()
ter = Tercero(tokens.paqueteria('cli-07'))
print('lo que dice el tercero de sí mismo (tools/list):')
for t in ter.conexion.listar():
    print(f'  {t.name:<24} readOnlyHint={t.annotations.read_only_hint!s:<5} {t.description}')
print('lo que pasa tu filtro (ofrecidas):')
for t, clase in ter.ofrecidas():
    print(f'  {t[\"function\"][\"name\"]:<24} clase={clase} {t[\"function\"][\"description\"]}')
ter.cerrar()"
EOF
paso "p7 4b" .venv/bin/python pipeline/conversar.py --mcp --paqueteria --temp 0 --cliente cli-07 "Mi pedido A-1056 viene con Paquetería Águila, guía AG763211. ¿Dónde viene?"
paso "p7 telefono" python3 mundo/telefono.py ver
paso "p7 tokens" .venv/bin/python medir.py tokens
paso "p7 verificar" .venv/bin/python verificar.py tercero

# paso 8 · medir
paso "p8 latencia" .venv/bin/python medir.py latencia
paso "p8 cache" .venv/bin/python medir.py cache
paso "p8 paridad" .venv/bin/python medir.py paridad --k 3
paso "p8 tercero" .venv/bin/python medir.py tercero --k 10
paso "p8 tabla" .venv/bin/python medir.py --tabla
paso "p8 verificar" .venv/bin/python verificar.py real medicion

# precálculos (en el caso y en el dojo)
pasoh "pc tokens" <<'EOF'
python3 -c "
import json
b = json.load(open('resultados/tokens.json'))['bloque']
llamadas = 150_000 * 6
extra = b['tus_8_mas_todo_el_tercero'] - b['tus_8_mas_track_package']
una = b['tus_8_mas_track_package'] - b['tus_8']
print(f'en el caso: 150,000 conversaciones × 6 llamadas al modelo = {llamadas:,} llamadas al día')
print(f'  track_package con tu descripción: +{una} tokens por llamada → {una * llamadas / 1e6:,.0f} millones al día')
print(f'  el tercero sin filtrar: {extra} tokens más que eso → {extra * llamadas / 1e6:,.0f} millones de tokens de prompt al día de más')"
EOF
pasoh "pc latencia" <<'EOF'
python3 -c "
import json
d = json.load(open('resultados/latencia.json'))
ms = d['agrega_ms']
turno = 3.5 * ms
print(f'MCP agrega ≈ {ms:.2f} ms por tool call (mediana, en esta Mac)')
print(f'en el caso: 3.5 tool calls por conversación → ≈ {turno:.1f} ms; contra el turno de 12 s (p95): {100 * turno / 12000:.3f} %')
print(f'una llamada al 4B en esta Mac: {d[\"llamada_4b\"][\"mediana_ms\"]:,.0f} ms (mediana) = {d[\"llamada_4b\"][\"mediana_ms\"] / ms:,.0f} veces lo que agrega MCP')"
EOF

# todo
paso "fin verificar" .venv/bin/python verificar.py
paso "fin parar" python3 mundo/servidor.py parar

# la ronda Construir solo arranca desde el esqueleto
paso "solo reiniciar" python3 mundo/reiniciar.py
paso "solo verificar" .venv/bin/python verificar.py mundo lista
