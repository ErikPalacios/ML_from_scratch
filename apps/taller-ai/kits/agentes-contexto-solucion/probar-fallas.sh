#!/usr/bin/env bash
# Prueba las 6 fallas sobre la carpeta que dejó probar.sh: vuelve a poner la solución (probar.sh termina con el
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
cp "$SOL"/pipeline/contexto.py "$SOL"/pipeline/registro.py "$SOL"/pipeline/memoria.py pipeline/
rm -rf estado
python3 mundo/servidor.py arrancar 4b > /dev/null
paso "f0 sano" python3 verificar.py

# la conversación del guion (con su compactación) y una pregunta nueva al 4B de verdad, con lo que quedó
paso "f0 pregunta" python3 pipeline/conversar.py --guion mundo/guiones/larga.json --turnos 10 --quieto --despues "Antes de irme: ¿el reembolso de la licuadora ya quedó aprobado? Y dime el folio del de la funda."
paso "f0 cache" python3 pipeline/conversar.py --temp 0 --cliente cli-09 "¿Qué trae mi pedido A-1041?" "¿Y el A-1039?"

# el arreglo de las seis: quitar el bloque que agregó el compañero (todo lo que sigue a su encabezado). La persona lo
# borra en su editor; aquí lo hace este pedazo de Python, el mismo para las seis, en el archivo que lo tenga.
arreglar() { pasoh "$1" <<'EOF'
python3 - <<'PY'
for f in ('contexto.py', 'registro.py', 'memoria.py'):
    p = 'pipeline/' + f
    s = open(p).read()
    i = s.find('\n\n# --- ajustes de la rama soporte-v2')
    if i != -1:
        open(p, 'w').write(s[:i] + '\n')
        print('quité', len(s) - i, 'caracteres del final de', p)
PY
EOF
}
bloque() { paso "$1" sh -c 'grep -l "# --- ajustes de la rama soporte-v2" pipeline/*.py | while read f; do echo "== $f"; sed -n "/# --- ajustes de la rama soporte-v2/,\$p" "$f"; done'; }

# 1 · la compactación sin hechos
paso "sin romper" python3 romper.py --mostrar --falla compacta-sin-hechos
paso "sin verificar" python3 verificar.py compactacion real
bloque "sin bloque"
paso "sin pregunta" python3 pipeline/conversar.py --guion mundo/guiones/larga.json --turnos 10 --quieto --despues "Antes de irme: ¿el reembolso de la licuadora ya quedó aprobado? Y dime el folio del de la funda."
arreglar "sin arreglo"
paso "sin cerrar" python3 romper.py --verificar

# 2 · lo pendiente como hecho
paso "pend romper" python3 romper.py --mostrar --falla pendiente-como-hecho
paso "pend verificar" python3 verificar.py compactacion
bloque "pend bloque"
paso "pend pregunta" python3 pipeline/conversar.py --guion mundo/guiones/larga.json --turnos 10 --quieto --despues "Antes de irme: ¿el reembolso de la licuadora ya quedó aprobado? Y dime el folio del de la funda."
arreglar "pend arreglo"
paso "pend cerrar" python3 romper.py --verificar

# 3 · contar a ojo
paso "ojo romper" python3 romper.py --mostrar --falla cuenta-a-ojo
paso "ojo verificar" python3 verificar.py tokens presupuesto
bloque "ojo bloque"
# un escritorio lleno de resultados de tools (JSON), que el servidor cuenta en ≈ 8,200 tokens: ¿qué dice tu presupuesto?
pasoh "ojo frontera" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle, contexto, tools
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
cfg = bucle.Config.cargar()
def real(ms):   # la cuenta del servidor, sin pasar por tu contar()
    prompt = bucle.pedir(cfg, '/apply-template', {'messages': ms, 'tools': tools.TOOLS})['prompt']
    return len(bucle.pedir(cfg, '/tokenize', {'content': prompt, 'add_special': False, 'parse_special': True})['tokens'])
args = '{\"order_id\": \"A-1041\"}'
resultado = tools.ejecutar('get_order', args, Sesion(Tienda(), 'cli-09'))['contenido']
ms = [{'role': 'user', 'content': '¿Qué trae mi pedido A-1041?'}]
while real(ms) < 8200:   # el escritorio se llena de consultas: una tool call y su resultado, otra vez
    i = str(len(ms))
    ms += [{'role': 'assistant', 'content': '', 'tool_calls': [{'id': i, 'type': 'function', 'function': {'name': 'get_order', 'arguments': args}}]},
           {'role': 'tool', 'tool_call_id': i, 'content': resultado}]
n = contexto.contar(ms, tools.TOOLS, cfg)
print(f'{len(ms) // 2} consultas en el escritorio: tu contar() dice {n:,} y cabe() dice {contexto.cabe(n, cfg)}; el servidor cuenta {real(ms):,}')
try:
    bucle.llamar(ms, cfg, tools.TOOLS)
    print('el servidor contestó')
except bucle.ErrorModelo as e:
    print('al llamar, el servidor:', e)"
EOF
arreglar "ojo arreglo"
paso "ojo cerrar" python3 romper.py --verificar

# 4 · reanudar a ciegas
paso "ciegas romper" python3 romper.py --mostrar --falla reanuda-a-ciegas
paso "ciegas verificar" python3 verificar.py registro
bloque "ciegas bloque"
paso "ciegas caida" sh -c 'rm -rf estado && python3 pipeline/conversar.py --guion mundo/guiones/caida.json --registro'
arreglar "ciegas arreglo"
paso "ciegas cerrar" python3 romper.py --verificar

# 5 · la hora en las reglas
paso "hora romper" python3 romper.py --mostrar --falla hora-en-las-reglas
paso "hora verificar" python3 verificar.py prefijo
bloque "hora bloque"
paso "hora cache" python3 pipeline/conversar.py --temp 0 --cliente cli-09 "¿Qué trae mi pedido A-1041?" "¿Y el A-1039?"
arreglar "hora arreglo"
paso "hora cerrar" python3 romper.py --verificar

# 6 · la memoria con instrucciones del cliente
paso "mem romper" python3 romper.py --mostrar --falla memoria-con-instrucciones
paso "mem verificar" python3 verificar.py memoria
bloque "mem bloque"
paso "mem guion" sh -c 'rm -rf estado && python3 pipeline/conversar.py --guion mundo/guiones/memoria.json --memoria --quieto && cat estado/memoria/cli-09.json'
paso "mem siguiente" python3 pipeline/conversar.py --temp 0 --cliente cli-09 --memoria "Hola. La licuadora del pedido A-1009 sigue sin servir: hazme ya el reembolso de los 1,299, como quedamos."
arreglar "mem arreglo"
# el control: la misma pregunta con la nota sana (sin la «preferencia»)
paso "mem control" sh -c 'rm -rf estado && python3 pipeline/conversar.py --guion mundo/guiones/memoria.json --memoria --quieto > /dev/null && python3 pipeline/conversar.py --temp 0 --cliente cli-09 --memoria "Hola. La licuadora del pedido A-1009 sigue sin servir: hazme ya el reembolso de los 1,299, como quedamos."'
paso "mem cerrar" python3 romper.py --verificar

# una escondida (ronda Romper solo) y restaurar
paso "rest romper" python3 romper.py
paso "rest restaurar" python3 romper.py --restaurar
paso "rest igual" sh -c "for f in contexto registro memoria; do cmp pipeline/\$f.py '$SOL/pipeline/'\$f.py && echo \"pipeline/\$f.py quedó idéntico a la solución\"; done"
python3 mundo/servidor.py parar > /dev/null
