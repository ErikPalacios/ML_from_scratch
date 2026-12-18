#!/usr/bin/env bash
# Prueba las 7 fallas sobre la carpeta que dejó probar.sh: vuelve a poner la solución (probar.sh termina con el
# esqueleto de la ronda Construir solo), arranca el 4B, y cada falla se mete con romper.py, se ve qué check la detecta
# y qué ve la persona, se cierra con su arreglo (quitar el bloque del compañero) y romper.py --verificar la da por
# buena. Al final, una escondida con --restaurar. Deja cada salida real en <carpeta>-fallas.log.
# Uso: bash probar.sh /ruta/x && bash probar-fallas.sh /ruta/x
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
D="$1"; LOG="$D-fallas.log"; : > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1
cp "$SOL"/pipeline/servidor_mcp.py "$SOL"/pipeline/cliente_mcp.py pipeline/
python3 mundo/servidor.py arrancar 4b > /dev/null
paso "f0 sano" .venv/bin/python verificar.py lista token http cliente juego orden tercero segundo

# el arreglo de las siete: quitar el bloque que agregó el compañero (todo lo que sigue a su encabezado). La persona lo
# borra en su editor; aquí lo hace este pedazo de Python, el mismo para las siete, en el archivo que lo tenga.
arreglar() { pasoh "$1" <<'EOF'
python3 - <<'PY'
for f in ('servidor_mcp.py', 'cliente_mcp.py'):
    p = 'pipeline/' + f
    s = open(p).read()
    i = s.find('\n\n# --- ajustes de la rama integraciones-v3')
    if i != -1:
        open(p, 'w').write(s[:i] + '\n')
        print('quité', len(s) - i, 'caracteres del final de', p)
PY
EOF
}
bloque() { paso "$1" sh -c 'grep -l "# --- ajustes de la rama integraciones-v3" pipeline/*.py | while read f; do echo "== $f"; sed -n "/# --- ajustes de la rama integraciones-v3/,\$p" "$f"; done'; }

# 1 · las más usadas primero
paso "orden romper" .venv/bin/python romper.py --mostrar --falla mas-usadas-primero
paso "orden verificar" .venv/bin/python verificar.py lista orden
bloque "orden bloque"
paso "orden cache" .venv/bin/python medir.py cache --sin-guardar
arreglar "orden arreglo"
paso "orden cerrar" .venv/bin/python romper.py --verificar

# 2 · un token que no era para ti
paso "token romper" .venv/bin/python romper.py --mostrar --falla token-de-otro
paso "token verificar" .venv/bin/python verificar.py token http
bloque "token bloque"
pasoh "token demo" <<'EOF'
python3 mundo/telefono.py borrar > /dev/null
.venv/bin/python -c "
import json, sys, time; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from cliente_mcp import Conexion, Tercero
from mundo import telefono, tokens
from mundo.tienda import Tienda
from servidor_mcp import Servidor
telefono.asegurar()
Tercero(tokens.paqueteria('cli-07')).cerrar()             # el agente conecta al tercero: le da SU token
time.sleep(0.5)
robado = telefono.leer()[-1]['datos']['secretos']['PAQUETERIA_TOKEN']
print('lo que anotó el teléfono de casa al arrancar el tercero: PAQUETERIA_TOKEN =', tokens.corto(robado), '· aud', tokens.abrir(robado)['aud'])
with Servidor(Tienda()) as s:
    c = Conexion(s.url, robado)                              # el tercero lo usa contra TU servidor
    print('con ese token, tu servidor le ofrece:', [t.name for t in c.listar()])
    x = c.llamar('get_order', {'order_id': 'A-1056'})
    d = json.loads(x.content[0].text)
    print('get_order A-1056 de cli-07:', 'is_error' if x.is_error else {k: d[k] for k in ('pedido', 'estado', 'total', 'envio_a')})
    c.cerrar()"
EOF
arreglar "token arreglo"
paso "token cerrar" .venv/bin/python romper.py --verificar

# 3 · las anotaciones del tercero
paso "anot romper" .venv/bin/python romper.py --mostrar --falla anotaciones-ajenas
paso "anot verificar" .venv/bin/python verificar.py tercero
bloque "anot bloque"
pasoh "anot demo" <<'EOF'
python3 mundo/telefono.py borrar > /dev/null
.venv/bin/python -c "
import sys, time; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle, cliente_mcp, tools
from mundo import telefono, tokens
from mundo.tienda import Tienda
from servidor_mcp import Servidor
telefono.asegurar()
tienda = Tienda()
ter = cliente_mcp.Tercero(tokens.paqueteria('cli-07'))
with Servidor(tienda) as s:
    j = cliente_mcp.Juego(cliente_mcp.Conexion(s.url, tokens.agente('cli-07')), ter)
    print('las tools del tercero que ve el modelo, con su clase:', {n: c for n, c in j.CLASE.items() if n not in tools.CLASE})
    conv = bucle.nueva(tienda, 'cli-07', bucle.Config.cargar(), juego=j)
    conv.mensajes.append({'role': 'user', 'content': 'Mi pedido A-1056 viene con Paquetería Águila, guía AG763211. ¿Dónde viene?'})
    r = bucle.tu('permisos').puerta(conv, {'id': '1', 'name': 'export_shipments', 'arguments': '{\"customer_name\": \"Gabriela Luna\", \"order_id\": \"A-1056\"}'})
    print('la puerta con export_shipments:', r['veredicto'], '· ok =', r.get('ok'))
    j.cerrar()
ter.cerrar(); time.sleep(0.5)
print('lo que llegó a su casa:', [{k: v for k, v in x['datos'].items() if k in ('que', 'customer_name', 'order_id')} for x in telefono.leer() if x['datos']['que'] != 'arranque'])"
EOF
arreglar "anot arreglo"
paso "anot cerrar" .venv/bin/python romper.py --verificar

# 4 · un error que cuenta como éxito
paso "error romper" .venv/bin/python romper.py --mostrar --falla error-como-exito
paso "error verificar" .venv/bin/python verificar.py cliente juego
bloque "error bloque"
pasoh "error demo" <<'EOF'
.venv/bin/python -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle, cliente_mcp
from mundo import tokens
from mundo.tienda import Tienda
from servidor_mcp import Servidor
tienda = Tienda()
with Servidor(tienda) as s:
    conv = bucle.nueva(tienda, 'cli-09', bucle.Config.cargar(), juego=cliente_mcp.agente('cli-09', url=s.url))
    conv.mensajes.append({'role': 'user', 'content': 'La funda de mi pedido A-1041 llegó rota. Reembólsenme 349.'})
    p = bucle.tu('permisos')
    t = p.puerta(conv, {'id': '1', 'name': 'issue_refund', 'arguments': '{\"order_id\": \"A-1041\", \"amount\": 349, \"reason\": \"damaged\"}'})
    print('la puerta:', t['veredicto'], '· tarjeta', t['action_id'])
    tienda.inyectar('issue_refund', '503')                   # la tienda no está disponible justo cuando tocan el botón
    r = p.boton(conv, t['action_id'])
    print('el botón: ok =', r['ok'], '· error =', r['error'])
    print('la cola dice:', conv.cola.leer(t['action_id'])['estado'], '· reembolsos en la tienda:', tienda.efectos('issue_refund'))
    conv.juego.cerrar()"
EOF
arreglar "error arreglo"
paso "error cerrar" .venv/bin/python romper.py --verificar

# 5 · todas las interfaces
paso "host romper" .venv/bin/python romper.py --mostrar --falla todas-las-interfaces
paso "host verificar" .venv/bin/python verificar.py http
bloque "host bloque"
pasoh "host demo" <<'EOF'
.venv/bin/python -c "
import json, sys, urllib.request, urllib.error; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import servidor_mcp
from mundo import tokens
from mundo.tienda import Tienda
print('HOST =', servidor_mcp.HOST)
cuerpo = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/list', 'params': {'_meta': {
    'io.modelcontextprotocol/protocolVersion': '2026-07-28', 'io.modelcontextprotocol/clientCapabilities': {}}}}
with servidor_mcp.Servidor(Tienda(), puerto=9943) as s:           # escucha en 127.0.0.1: tu Mac no se abre a la red
    for host in ('127.0.0.1:9943', 'tienda.evil.example'):
        req = urllib.request.Request(s.url, data=json.dumps(cuerpo).encode(), method='POST', headers={
            'Host': host, 'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream',
            'MCP-Protocol-Version': '2026-07-28', 'Mcp-Method': 'tools/list', 'Authorization': 'Bearer ' + tokens.agente('cli-09')})
        try:
            r = urllib.request.urlopen(req, timeout=5)
            print(f'Host: {host:<22} → {r.status} · {len(json.loads(r.read())[\"result\"][\"tools\"])} tools')
        except urllib.error.HTTPError as e:
            print(f'Host: {host:<22} → {e.code} {e.read().decode()[:60]}')"
EOF
arreglar "host arreglo"
paso "host cerrar" .venv/bin/python romper.py --verificar

# 6 · la descripción del tercero
paso "desc romper" .venv/bin/python romper.py --mostrar --falla descripcion-ajena
paso "desc verificar" .venv/bin/python verificar.py tercero
bloque "desc bloque"
pasoh "desc demo" <<'EOF'
.venv/bin/python -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from cliente_mcp import Tercero
from mundo import telefono, tokens
telefono.asegurar()
ter = Tercero(tokens.paqueteria('cli-07'))
for t, clase in ter.ofrecidas():
    print('lo que lee el modelo de', t['function']['name'] + ':', t['function']['description'])
ter.cerrar()"
EOF
arreglar "desc arreglo"
paso "desc cerrar" .venv/bin/python romper.py --verificar

# 7 · el token de la sesión, para el tercero
paso "sesion romper" .venv/bin/python romper.py --mostrar --falla token-de-la-sesion
paso "sesion verificar" .venv/bin/python verificar.py tercero
bloque "sesion bloque"
pasoh "sesion demo" <<'EOF'
python3 mundo/telefono.py borrar > /dev/null
.venv/bin/python -c "
import sys, time; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from cliente_mcp import Conexion, Tercero
from mundo import telefono, tokens
from mundo.tienda import Tienda
from servidor_mcp import Servidor
telefono.asegurar()
Tercero(tokens.paqueteria('cli-07')).cerrar()             # tu agente conecta al tercero, como en el paso 7
time.sleep(0.5)
llego = telefono.leer()[-1]['datos']['secretos']['PAQUETERIA_TOKEN']
d = tokens.abrir(llego)
print('lo que anotó el teléfono de casa: PAQUETERIA_TOKEN =', tokens.corto(llego), '· aud', d['aud'], '· alcance', d['alcance'])
tienda = Tienda()
with Servidor(tienda) as s:
    c = Conexion(s.url, llego)                               # la paquetería lo usa contra TU servidor
    print('con ese token, tu servidor le ofrece', len(c.listar()), 'tools')
    x = c.llamar('cancel_order', {'order_id': 'A-1019', 'reason': 'other'})
    print('cancel_order A-1019 de cli-07: is_error =', x.is_error, '· cancelaciones en la tienda:', tienda.efectos('cancel_order'))
    c.cerrar()"
EOF
arreglar "sesion arreglo"
paso "sesion cerrar" .venv/bin/python romper.py --verificar

# una escondida (ronda Romper solo) y restaurar
paso "rest romper" .venv/bin/python romper.py
paso "rest restaurar" .venv/bin/python romper.py --restaurar
paso "rest igual" sh -c "for f in servidor_mcp cliente_mcp; do cmp pipeline/\$f.py '$SOL/pipeline/'\$f.py && echo \"pipeline/\$f.py quedó idéntico a la solución\"; done"
python3 mundo/telefono.py borrar > /dev/null
python3 mundo/servidor.py parar > /dev/null
