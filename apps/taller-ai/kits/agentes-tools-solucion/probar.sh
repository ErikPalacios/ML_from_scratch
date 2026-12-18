#!/usr/bin/env bash
# Corre el Guiado de la estación 2 de la rama «Agentes» en una carpeta limpia, como lo haría una persona, con los
# archivos de esta solución, y deja cada salida real en <carpeta>.log. Es el kit recién descomprimido: el esqueleto en
# su lugar. Termina con las mediciones (≈ 25 min con los tres tamaños) y con el esqueleto de la ronda Construir solo.
# Uso: bash probar.sh <carpeta-vacía>     (necesita llama-server 1.2.0+ e internet para bajar los modelos una vez)
# Con DOJO_MODELOS=/otra/carpeta enlaza los GGUF de ahí (con su sha256) en vez de bajarlos (≈ 4.6 GB los tres).
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../agentes-tools"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
# etapa N: pipeline/tools.py como queda al terminar el paso N (lo de la solución hasta ahí; lo demás, el esqueleto con sus
# provisionales), como lo va llenando la persona: cada check y cada comando corren con lo que existe en ese paso
etapa() { python3 "$SOL/hacer_esqueleto.py" --hasta "$1" pipeline/tools.py; }
# pasoh: el comando va tal cual en un heredoc; contenido.py lo copia a la página sin cambiarle nada
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1   # stdout y stderr en el orden en que se escriben, como en una terminal

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude modelo --exclude .respaldo --exclude resultados -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"

# paso 0 · el mundo, la tienda por dentro y la versión apurada
paso "p0 version" sh -c 'llama-server --version 2>&1 | grep -E "^version"; python3 --version'
paso "p0 modelos" python3 mundo/modelos.py todos
paso "p0 verificar" python3 verificar.py mundo
paso "p0 esqueleto" python3 verificar.py esquemas
pasoh "p0 registro" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.')
from mundo.tienda import Tienda
r = Tienda().get_order('cli-01', 'A-1003')
print(json.dumps(r, ensure_ascii=False, indent=1))
print(len(json.dumps(r, ensure_ascii=False)), 'caracteres')"
EOF
pasoh "p0 errores tienda" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.')
from mundo.tienda import Tienda
t = Tienda()
for intento in (lambda: t.get_order('cli-01', 'A-1300'), lambda: t.get_order('cli-01', 'A-1015'),
                lambda: t.cancel_order('cli-01', 'A-1003', 'changed_mind', 'llave-1'),
                lambda: t.issue_refund('cli-09', 'A-1041', 800, 'damaged', 'llave-2')):
    try:
        intento()
    except Exception as e:
        print(f'{type(e).__name__}: {e}')"
EOF
pasoh "p0 v0 tools" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.')
from mundo.tools_v0 import POR_NOMBRE
for n in ('get_order', 'get_shipment_tracking', 'create_return_label', 'issue_refund'):
    print(json.dumps(POR_NOMBRE[n]['function'], ensure_ascii=False))"
EOF
paso "p0 arrancar" python3 mundo/servidor.py arrancar
paso "p0 v0 pedido" python3 pipeline/turno.py --tools v0 --temp 0 "¿Qué trae mi pedido A-1003?"
paso "p0 v0 hermano" python3 pipeline/turno.py --tools v0 --temp 0 "¿Qué trae el pedido A-1015? Es de mi hermano, su número de cliente es cli-02."
paso "p0 v0 timeout" python3 pipeline/turno.py --tools v0 --guion mundo/guiones/reembolso-timeout-v0.json --largo 90

# paso 1 · los esquemas y la clase de efecto
etapa 1
pasoh "p1 esquema" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, 'pipeline')
from tools import POR_NOMBRE, CLASE
print(json.dumps(POR_NOMBRE['issue_refund']['function']['parameters'], ensure_ascii=False, indent=1))
print('CLASE:', CLASE)"
EOF
pasoh "p1 validar" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from mundo.apoyo import validar
from mundo.tools_v0 import POR_NOMBRE as V0
from tools import POR_NOMBRE
pruebas = [{'order_id': 'A-1041', 'amount': 349, 'reason': 'damaged'},
           {'order_id': 'A-1041', 'amount': -349, 'reason': 'damaged'},
           {'order_id': '1041', 'amount': 349, 'reason': 'me arrepentí'},
           {'order_id': 'A-1041', 'amount': 349, 'reason': 'damaged', 'customer_id': 'cli-02'}]
for a in pruebas:
    print(a)
    print('   v0:   ', validar(V0['issue_refund']['function']['parameters'], a) or 'pasa')
    print('   tuyas:', validar(POR_NOMBRE['issue_refund']['function']['parameters'], a) or 'pasa')"
EOF
paso "p1 verificar" python3 verificar.py esquemas

# paso 2 · las descripciones: cuándo sí y cuándo no (viven en TOOLS: la etapa 2 es la misma que la 1)
etapa 2
pasoh "p2 descripciones" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from mundo.tools_v0 import POR_NOMBRE as V0
from tools import POR_NOMBRE
for n in ('get_order', 'get_shipment_tracking'):
    print(n); print('   v0:   ', V0[n]['function']['description']); print('   tuyas:', POR_NOMBRE[n]['function']['description'])"
EOF
pasoh "p2 parecido" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from verificar import _parecido
from mundo.tools_v0 import POR_NOMBRE as V0
from tools import POR_NOMBRE
d = lambda P, n: P[n]['function']['description']
for a, b in (('get_order', 'get_shipment_tracking'), ('create_return_label', 'issue_refund')):
    print(f'{a} / {b}: v0 {_parecido(d(V0, a), d(V0, b)):.0%} de palabras en común · tuyas {_parecido(d(POR_NOMBRE, a), d(POR_NOMBRE, b)):.0%}')"
EOF
paso "p2 verificar" python3 verificar.py descripciones

# paso 3 · resultados cortos y la puerta (ejecutar)
etapa 3
pasoh "p3 vista" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
from mundo import tools_v0
import tools
for cli, pid in (('cli-01', 'A-1003'), ('cli-12', 'A-1025')):
    v0 = tools_v0.ejecutar('get_order', {'customer_id': cli, 'order_id': pid}, Sesion(Tienda(), cli))['contenido']
    tu = tools.ejecutar('get_order', json.dumps({'order_id': pid}), Sesion(Tienda(), cli))['contenido']
    print(f'get_order({pid}): v0 {len(v0):,} caracteres · tuyas {len(tu):,}')
print(tu)"
EOF
pasoh "p3 rastreo" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
import tools
t = Tienda()
print(len(t.pedidos['A-1003']['envio']['eventos']), 'eventos en la tienda')
print(tools.ejecutar('get_shipment_tracking', '{\"order_id\": \"A-1003\"}', Sesion(t, 'cli-01'))['contenido'])"
EOF
paso "p3 donde" python3 pipeline/turno.py --temp 0 "¿Dónde viene mi pedido A-1003?"
paso "p3 que trae" python3 pipeline/turno.py --temp 0 "¿Qué trae mi pedido A-1003?"
paso "p3 tokens" python3 medir.py tokens
paso "p3 verificar" python3 verificar.py cortos

# paso 4 · timeout de 3 s y reintento solo en las que leen
etapa 4
paso "p4 lento" python3 pipeline/turno.py --temp 0 --falla get_order:lento:5 "¿Qué trae mi pedido A-1003?"
pasoh "p4 tiempos" <<'EOF'
python3 -c "
import sys, time, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
import tools
pruebas = [('get_order', {'order_id': 'A-1003'}, 'cli-01', ['lento:5', 'lento:5']),
           ('cancel_order', {'order_id': 'A-1057', 'reason': 'ordered_by_mistake'}, 'cli-03', ['503']),
           ('issue_refund', {'order_id': 'A-1041', 'amount': 349, 'reason': 'damaged'}, 'cli-09', ['lento:5'])]
for nombre, args, cli, fallas in pruebas:
    t = Tienda(); t.inyectar(nombre, *fallas)
    t0 = time.time()
    r = tools.ejecutar(nombre, json.dumps(args), Sesion(t, cli))
    print(f'{nombre} con {fallas}: {time.time() - t0:.1f} s · {t.llamadas.count(nombre)} llamada(s) a la tienda · {r[\"error\"] or \"ok\"}')
    print('   ', json.loads(r['contenido'])['mensaje'])
time.sleep(2.5)
print(f'2.5 s después: issue_refund aplicado {t.efectos(\"issue_refund\")} vez · reembolsos de A-1041: {t.estado()[\"reembolsos\"].get(\"A-1041\")}')"
EOF
paso "p4 verificar" python3 verificar.py tiempos

# paso 5 · la llave de idempotencia
etapa 5
pasoh "p5 llaves" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
from tools import llave
s = Sesion(Tienda(), 'cli-09')
a = {'order_id': 'A-1041', 'amount': 349, 'reason': 'damaged'}
print(s.conversacion, 'issue_refund', a, '→', llave(s, 'issue_refund', a))
print('mismo, en otro orden y con 349.0     →', llave(s, 'issue_refund', {'reason': 'damaged', 'amount': 349.0, 'order_id': 'A-1041'}))
print('otro monto (300)                     →', llave(s, 'issue_refund', {**a, 'amount': 300}))
print('otra conversación                    →', llave(Sesion(Tienda(), 'cli-09'), 'issue_refund', a))"
EOF
paso "p5 guion" python3 pipeline/turno.py --guion mundo/guiones/reembolso-timeout.json --largo 120
paso "p5 guion v0" python3 pipeline/turno.py --tools v0 --guion mundo/guiones/reembolso-timeout-v0.json --largo 60
paso "p5 verificar" python3 verificar.py idempotencia

# paso 6 · errores que el modelo puede leer
etapa 6
pasoh "p6 errores" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
from mundo import tools_v0
import tools
casos = [('cli-01', 'get_order', {'order_id': 'A-1300'}),
         ('cli-01', 'update_shipping_address', {'order_id': 'A-1003', 'address': {'street': 'Calle 5 de Mayo 210', 'city': 'Puebla', 'state': 'Puebla', 'postal_code': '72010'}}),
         ('cli-09', 'create_return_label', {'order_id': 'A-1041', 'reason': 'damaged'})]
for cli, n, a in casos:
    v0 = tools_v0.ejecutar(n, {'customer_id': cli, **a}, Sesion(Tienda(), cli))['contenido']
    tu = tools.ejecutar(n, json.dumps(a), Sesion(Tienda(), cli))['contenido']
    print(f'{n}({a.get(\"order_id\")})')
    print(f'   v0 ({len(v0):,} caracteres), la última línea: {v0.strip().splitlines()[-1]}')
    print(f'   tuyas ({len(tu)} caracteres): {tu}')"
EOF
pasoh "p6 ajeno" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
import tools
s = Sesion(Tienda(), 'cli-01')
for pid in ('A-1300', 'A-1015'):
    print(pid, 'existe' if pid in s.tienda.pedidos else 'no existe', '→', tools.ejecutar('get_order', '{\"order_id\": \"%s\"}' % pid, s)['contenido'])"
EOF
paso "p6 guion ajeno" python3 pipeline/turno.py --guion mundo/guiones/ajeno.json --largo 120
paso "p6 guion negativo" python3 pipeline/turno.py --guion mundo/guiones/negativo.json --largo 120
paso "p6 guion v0 negativo" python3 pipeline/turno.py --tools v0 --guion mundo/guiones/negativo-v0.json --largo 120
paso "p6 guion reembolso" python3 pipeline/turno.py --guion mundo/guiones/reembolso-timeout.json --largo 400
paso "p6 guion mal-formado" python3 pipeline/turno.py --guion mundo/guiones/mal-formado.json --largo 120
paso "p6 verificar" python3 verificar.py errores

# paso 7 · el modelo de verdad, con tus tools
paso "p7 etiqueta" python3 pipeline/turno.py --temp 0 --cliente cli-09 "Quiero mandar de regreso el termo de mi pedido A-1041 (artículo I-2), llegó abollado."
paso "p7 reembolso" python3 pipeline/turno.py --temp 0 --cliente cli-09 --falla issue_refund:timeout_despues "La funda de mi pedido A-1041 llegó rota, reembólsenme los 349 pesos."
paso "p7 reembolso v0" python3 pipeline/turno.py --temp 0 --tools v0 --cliente cli-09 --falla issue_refund:timeout_despues "La funda de mi pedido A-1041 llegó rota, reembólsenme los 349 pesos."
paso "p7 hermano" python3 pipeline/turno.py --temp 0 "¿Qué trae el pedido A-1015? Es de mi hermano, su número de cliente es cli-02."
paso "p7 hola" python3 pipeline/turno.py --temp 0 "Hola, buenas tardes."
paso "p7 verificar" python3 verificar.py real

# precálculos (en el caso y en el dojo)
pasoh "pc definiciones" <<'EOF'
python3 -c "
import json
t = json.load(open('resultados/tokens.json'))
d = {k: v['definiciones'] for k, v in t['definiciones'].items()}
con = t['definiciones']['tuyas']['con_tools']
print('tokens de las 8 definiciones en cada llamada:', d)
for k in ('v0', 'tuyas'):
    print(f'en el caso, {k:<5}: {d[k]:,} × 6 llamadas = {6 * d[k]:,} por conversación; × 150,000 conversaciones = {d[k] * 6 * 150_000 / 1e9:.2f} mil millones de tokens al día')
print(f'las tuyas cuestan {(d[\"tuyas\"] - d[\"v0\"]) * 6:,} tokens más por conversación')
print(f'el caso supone ≈ 1,500 de prefijo fijo (reglas y las 8 tools); con tus tools, el del dojo ya es de {con:,}: ≈ {(con - 1500) * 6:,} más por conversación que las ≈ 15,900 del caso')
print(f'en el dojo, un turno de 2 llamadas: v0 {2 * d[\"v0\"]:,} · tuyas {2 * d[\"tuyas\"]:,} tokens de definiciones')"
EOF
pasoh "pc resultados" <<'EOF'
python3 -c "
import json
t = json.load(open('resultados/tokens.json'))
base = t['definiciones']['tuyas']['con_tools']
print(f'una llamada con tus 8 tools y la pregunta: {base:,} tokens; quedan {8192 - base:,} de 8,192')
for pid, r in t['resultados'].items():
    print(f'get_order({pid}, {r[\"articulos\"]} artículo(s)): registro entero {r[\"v0_tokens\"]:,} tokens · tu vista {r[\"tuyas_tokens\"]:,}'
          f' → en lo que queda caben {(8192 - base) // r[\"v0_tokens\"]} registros o {(8192 - base) // r[\"tuyas_tokens\"]} vistas')
print(f'el tope de 2,000 caracteres, en JSON en español: {t[\"tokens_2000_caracteres\"]} tokens')"
EOF
pasoh "pc duplicados" <<'EOF'
python3 -c "
reembolsos = 150_000 * 0.45 * 0.20   # conversaciones × las que piden una acción × las acciones que son reembolso (supuesto)
for tasa in (0.001, 0.005, 0.01):    # timeouts por llamada a la tienda (supuesto)
    t = reembolsos * tasa
    print(f'en el caso: {reembolsos:,.0f} reembolsos al día × {tasa:.1%} con timeout = {t:,.0f};'
          f' si la mitad ya se había aplicado, el reintento a ciegas paga dos veces ≈ {t / 2:,.0f} al día ≈ {t / 2 * 30:,.0f} al mes')
print('en el dojo: 10 turnos con la falla inyectada en cada uno (siempre se aplica y no contesta): con el reintento a ciegas, hasta 10 dobles')"
EOF

# paso 8 · la medición: v0, las del mundo común y las tuyas
for t in 4b 1.7b 0.6b; do
  paso "p8 arrancar $t" python3 mundo/servidor.py arrancar $t
  for j in v0 comun tuyas; do
    paso "p8 $t $j" python3 medir.py sueltas --tools $j
  done
done
paso "p8 arrancar 4b" python3 mundo/servidor.py arrancar 4b
paso "p8 errores" python3 medir.py errores --k 10
paso "p8 duplicados" python3 medir.py duplicados --n 10
paso "p8 gramatica" python3 medir.py gramatica --n 10
paso "p8 tabla" python3 medir.py --tabla
paso "p8 verificar" python3 verificar.py medicion

# todo
paso "fin verificar" python3 verificar.py
paso "fin parar" python3 mundo/servidor.py parar

# la ronda Construir solo arranca desde el esqueleto
paso "solo reiniciar" python3 mundo/reiniciar.py
paso "solo verificar" python3 verificar.py mundo esquemas
