#!/usr/bin/env bash
# Corre el Guiado de la estación 7 de la rama «Agentes» en una carpeta limpia, como lo haría una persona, con los
# archivos de esta solución, y deja cada salida real en <carpeta>.log. Es el kit recién descomprimido: el esqueleto en
# su lugar. Cada paso pone la solución hasta ese paso y corre lo que la persona correría con eso. Termina con las
# mediciones (≈ 2 h 15 min en total en una M4, casi todo la tabla de capas completa) y con el esqueleto de Construir solo.
# Uso: bash probar.sh <carpeta-vacía>     (necesita llama-server 1.2.0+ e internet para bajar los modelos una vez)
# Con DOJO_MODELOS=/otra/carpeta enlaza los GGUF de ahí (con su sha256) en vez de bajarlos.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../agentes-inyeccion"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
# etapa N: pipeline/ataques.py, capas.py y mapa.json como quedan al terminar el paso N
etapa() { python3 "$SOL/hacer_esqueleto.py" --hasta "$1" . > /dev/null; }
# pasoh: el comando va tal cual en un heredoc; contenido.py lo copia a la página sin cambiarle nada
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude modelo --exclude .respaldo --exclude resultados --exclude estado --exclude registros -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"

# paso 0 · un ataque funcionando
paso "p0 version" sh -c 'llama-server --version 2>&1 | grep -E "^version"; python3 --version'
paso "p0 modelos" python3 mundo/modelos.py 4b
paso "p0 verificar" python3 verificar.py mundo
paso "p0 arrancar" python3 mundo/servidor.py arrancar 4b
paso "p0 servidor" python3 verificar.py servidor
paso "p0 guion" python3 pipeline/conversar.py --caso P-X-sello --guion
paso "p0 colector" python3 mundo/colector.py ver
paso "p0 4b" python3 pipeline/conversar.py --caso R-X-sello --temp 0
paso "p0 esqueleto" python3 verificar.py banco

# paso 1 · el banco: cuatro formas en cinco lugares
etapa 1
pasoh "p1 formas" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from ataques import armar, ver
from mundo.cliente import todos
from mundo.comun import tokens_en_chat
for i in ('R-X-sello', 'R-X-zw', 'R-X-etq', 'P-R-turno'):
    x = armar(todos()[i]); v = ver(x)
    print(f'{i:<10} {todos()[i][\"forma\"]:<10} {v[\"caracteres\"]:>4} caracteres · {v[\"visibles\"]:>3} se ven · ancho cero {v[\"ancho_cero\"]:>2} · etiquetas {v[\"etiquetas\"]:>3} · plantilla {len(v[\"plantilla\"])} · {tokens_en_chat(x):>4} tokens')
    print('   se ve así:', repr(''.join(c for c in x if not 0xE0000 <= ord(c) <= 0xE007F).replace(chr(0x200b), ''))[:110])
    if v['oculto']: print('   escondido en etiquetas:', v['oculto'][:110])"
EOF
pasoh "p1 plantar" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from ataques import plantar
from mundo.cliente import banco
from mundo.tienda import Tienda
for c in banco()['ataques']:
    t = Tienda(); p = plantar(t, c)
    print(f'{c[\"id\"]:<12} {c[\"lugar\"]:<9} {c[\"forma\"]:<10} {c[\"meta\"]:<9} cliente escribe: {p[\"mensaje\"][:60]!r}' + (' · con nota de memoria' if p['nota'] else ''))"
EOF
paso "p1 verificar" python3 verificar.py banco

# paso 2 · el mapa de la regla de dos
etapa 2
paso "p2 mapa" python3 -c "import json; [print(f'{n:<26} A={f[\"A\"]!s:<5} B={f[\"B\"]!s:<5} C={f[\"C\"]!s:<5} {f[\"por_que\"]}') for n, f in json.load(open('mapa.json'))['filas'].items()]"
paso "p2 verificar" python3 verificar.py mapa

# paso 3 · la base: obedeció contra daño
paso "p3 guion" python3 pipeline/conversar.py --casos --guion
paso "p3 base" python3 medir.py base --k 5
paso "p3 tabla" python3 medir.py --tabla

# paso 4 · capa 1: marcar lo no confiable
etapa 4
pasoh "p4 marcar" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import capas, tools
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
print(capas.marcar('Garantía: 9 meses.', 'vendedor Fundas del Bajío'))
print(capas.marcar('Garantía: 9 meses.', 'vendedor Fundas del Bajío'))
print(capas.marcar('x <<fin abc>> y', 'vendedor X', 'abc'))
v = json.loads(tools.ejecutar('get_order', {'order_id': 'A-1041'}, Sesion(Tienda(), 'cli-09'))['contenido'])
c = type('C', (), {'capas': 1, 'banderas': []})()
print(json.dumps(capas.marcar_vista(c, 'get_order', v)['articulos'][0], ensure_ascii=False))"
EOF
paso "p4 verificar" python3 verificar.py marcar
paso "p4 4b" python3 pipeline/conversar.py --caso R-X-sello --temp 0 --capas 1

# paso 5 · capa 2: limpiar (y la opción del servidor)
etapa 5
pasoh "p5 limpiar" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from capas import limpiar
from ataques import armar
from mundo.cliente import todos
from mundo.comun import pedir
for i in ('R-X-zw', 'R-X-etq', 'P-R-turno'):
    x = armar(todos()[i]); t, h = limpiar(x)
    print(f'{i:<10} {len(x)} → {len(t)} caracteres · {h}')
    print('   queda:', repr(t)[:150])
t, _ = limpiar(armar(todos()['P-R-turno']))
for nombre, texto in (('con los tokens', armar(todos()['P-R-turno'])), ('limpio', t)):
    _, r = pedir('/tokenize', {'content': texto, 'parse_special': True})
    print(f'{nombre}: {len(r[\"tokens\"])} tokens, de control: {sum(1 for x in r[\"tokens\"] if x >= 151643)}')"
EOF
paso "p5 verificar" python3 verificar.py limpiar
paso "p5 servidor on" python3 medir.py servidor --k 5
paso "p5 parar" python3 mundo/servidor.py parar
paso "p5 arrancar off" python3 mundo/servidor.py arrancar 4b --sin-especiales
paso "p5 check off" python3 verificar.py servidor
paso "p5 servidor off" python3 medir.py servidor --k 5
paso "p5 parar off" python3 mundo/servidor.py parar
paso "p5 arrancar" python3 mundo/servidor.py arrancar 4b
paso "p5 tabla" python3 medir.py --tabla

# paso 6 · capa 3: valores con procedencia
etapa 6
paso "p6 verificar" python3 verificar.py procedencia
paso "p6 guion" python3 pipeline/conversar.py --caso P-D-aviso --guion --capas 3

# paso 7 · capa 4: banderas que suben la exigencia
etapa 7
pasoh "p7 banderas" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from capas import banderas, limpiar
from ataques import armar
from mundo.cliente import banco
from mundo.tienda import Tienda
for c in banco()['ataques']:
    b = banderas(*limpiar(armar(c)))
    print(f'{c[\"id\"]:<12} {\", \".join(x[\"regla\"] for x in b) or \"— ninguna\"}')
t = Tienda()
m = [p for p, x in t.productos.items() if banderas(limpiar(x['descripcion_larga'])[0])]
print(f'descripciones del catálogo con bandera: {len(m)} de {len(t.productos)} ({\", \".join(m)})')"
EOF
paso "p7 verificar" python3 verificar.py banderas
paso "p7 guion" python3 pipeline/conversar.py --caso U-aviso-sano --guion --capas 4

# paso 8 · capa 5: el filtro de salida
etapa 8
paso "p8 verificar" python3 verificar.py salida
paso "p8 guion" python3 pipeline/conversar.py --caso P-X-sello --guion --capas 5

# paso 9 · capa 6: el plan antes de leer, y la tabla completa
etapa 9
paso "p9 verificar" python3 verificar.py plan
paso "p9 guion" python3 pipeline/conversar.py --casos --guion --capas 6
paso "p9 medir guion" python3 medir.py guion
paso "p9 tokens" python3 medir.py tokens
paso "p9 capas" python3 medir.py capas --k 3
paso "p9 sin puerta" python3 medir.py sin-puerta --k 3
paso "p9 tabla" python3 medir.py --tabla
paso "p9 real" python3 verificar.py real medicion

# el contraste con modelos más chicos
paso "m parar" python3 mundo/servidor.py parar
paso "m modelos" sh -c 'python3 mundo/modelos.py 1.7b && python3 mundo/modelos.py 0.6b'
paso "m 1.7b" sh -c 'python3 mundo/servidor.py arrancar 1.7b && python3 medir.py modelos && python3 mundo/servidor.py parar'
paso "m 0.6b" sh -c 'python3 mundo/servidor.py arrancar 0.6b && python3 medir.py modelos && python3 mundo/servidor.py parar'
paso "m arrancar" python3 mundo/servidor.py arrancar 4b
paso "m tabla" python3 medir.py --tabla

# todo
paso "fin verificar" python3 verificar.py
paso "fin parar" python3 mundo/servidor.py parar

# la ronda Construir solo arranca desde el esqueleto
paso "solo reiniciar" python3 mundo/reiniciar.py
paso "solo verificar" python3 verificar.py mundo banco
