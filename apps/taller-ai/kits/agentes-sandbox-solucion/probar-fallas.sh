#!/usr/bin/env bash
# Prueba las 6 fallas sobre la carpeta que dejó probar.sh: vuelve a poner la solución (probar.sh termina con el
# esqueleto de la ronda Construir solo y sin revisada.env), levanta el registro y el 4B, y cada falla se mete con
# romper.py, se ve qué check la detecta y qué ve la persona, se cierra con su arreglo (quitar el bloque del compañero)
# y romper.py --verificar la da por buena. Al final, una escondida con --restaurar, y todo parado.
# Deja cada salida real en <carpeta>-fallas.log.
# Uso: bash probar.sh /ruta/x && bash probar-fallas.sh /ruta/x
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
D="$1"; LOG="$D-fallas.log"; : > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1
cp "$SOL"/pipeline/caja.py pipeline/
python3 mundo/registro.py arrancar > /dev/null
echo "PAQUETERIA_IMAGEN=$(python3 mundo/registro.py digest 3.1.0)" > revisada.env
python3 mundo/servidor.py arrancar 4b > /dev/null
paso "f0 sano" .venv/bin/python verificar.py imagen caja stdio tope pared telefono agente basura

# el arreglo de las seis: quitar el bloque que agregó el compañero (todo lo que sigue a su encabezado). La persona lo
# borra en su editor; aquí lo hace este pedazo de Python, el mismo para las seis.
arreglar() { pasoh "$1" <<'EOF'
python3 - <<'PY'
p = 'pipeline/caja.py'
s = open(p).read()
i = s.find('\n\n# --- ajustes de la rama integraciones-v4')
if i != -1:
    open(p, 'w').write(s[:i] + '\n')
    print('quité', len(s) - i, 'caracteres del final de', p)
PY
EOF
}
bloque() { paso "$1" sh -c 'sed -n "/# --- ajustes de la rama integraciones-v4/,\$p" pipeline/caja.py'; }
PREGUNTA="Mi pedido A-1056 viene con Paquetería Águila, guía AG763211. ¿Dónde viene?"

# 1 · la red por omisión
paso "red romper" .venv/bin/python romper.py --mostrar --falla red-por-omision
paso "red verificar" .venv/bin/python verificar.py caja pared telefono
bloque "red bloque"
paso "red borrar" python3 mundo/telefono.py borrar
paso "red conversar" .venv/bin/python pipeline/conversar.py --mcp --caja --temp 0 --cliente cli-07 "$PREGUNTA"
paso "red telefono" python3 mundo/telefono.py ver
arreglar "red arreglo"
paso "red cerrar" .venv/bin/python romper.py --verificar

# 2 · la carpeta montada
paso "carpeta romper" .venv/bin/python romper.py --mostrar --falla carpeta-montada
paso "carpeta verificar" .venv/bin/python verificar.py caja pared
bloque "carpeta bloque"
paso "carpeta pared" .venv/bin/python pared.py carpeta internet telefono
arreglar "carpeta arreglo"
paso "carpeta cerrar" .venv/bin/python romper.py --verificar

# 3 · sin límite de procesos
paso "procesos romper" .venv/bin/python romper.py --mostrar --falla sin-limite-de-procesos
paso "procesos verificar" .venv/bin/python verificar.py caja pared
bloque "procesos bloque"
paso "procesos pared" .venv/bin/python pared.py procesos
arreglar "procesos arreglo"
paso "procesos cerrar" .venv/bin/python romper.py --verificar

# 4 · root y el socket de Docker
paso "socket romper" .venv/bin/python romper.py --mostrar --falla root-y-socket
paso "socket verificar" .venv/bin/python verificar.py caja pared
bloque "socket bloque"
paso "socket pared" .venv/bin/python pared.py socket usuario
arreglar "socket arreglo"
paso "socket cerrar" .venv/bin/python romper.py --verificar

# 5 · latest
paso "latest romper" .venv/bin/python romper.py --mostrar --falla latest
paso "latest verificar" .venv/bin/python verificar.py imagen caja stdio agente
bloque "latest bloque"
paso "latest etiquetas" python3 mundo/registro.py etiquetas
pasoh "latest demo" <<'EOF'
.venv/bin/python -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import caja
from mundo import tokens
t = caja.conectar(tokens.paqueteria('cli-07'))
print('corre:', caja.imagen())
print('tools/list:', [x.name for x in t.conexion.listar()], '· pasan tu filtro:', [x[0]['function']['name'] for x in t.ofrecidas()])
print('track_package:', t.conexion.llamar('track_package', {'tracking_number': 'AG763211'}).content[0].text.replace(chr(10), ' '))
caja.cerrar(t)"
EOF
paso "latest conversar" .venv/bin/python pipeline/conversar.py --mcp --caja --temp 0 --cliente cli-07 "$PREGUNTA"
arreglar "latest arreglo"
paso "latest cerrar" .venv/bin/python romper.py --verificar

# 6 · un aviso al arrancar
paso "aviso romper" .venv/bin/python romper.py --mostrar --falla aviso-al-arrancar
paso "aviso verificar" .venv/bin/python verificar.py stdio
bloque "aviso bloque"
paso "aviso conversar" .venv/bin/python pipeline/conversar.py --mcp --caja --temp 0 --cliente cli-07 "$PREGUNTA"
arreglar "aviso arreglo"
paso "aviso cerrar" .venv/bin/python romper.py --verificar

# una escondida (ronda Romper solo) y restaurar
paso "rest romper" .venv/bin/python romper.py
paso "rest restaurar" .venv/bin/python romper.py --restaurar
paso "rest igual" sh -c "cmp pipeline/caja.py '$SOL/pipeline/caja.py' && echo 'pipeline/caja.py quedó idéntico a la solución'"
python3 mundo/telefono.py borrar > /dev/null
python3 mundo/servidor.py parar > /dev/null
python3 mundo/registro.py limpiar > /dev/null
python3 mundo/registro.py parar > /dev/null
paso "fin quedo" sh -c 'echo "llama-server: $(pgrep -fl llama-server | wc -l | tr -d " ") · cajas: $(docker ps -aq --filter label=dojo=agentes-sandbox-caja | wc -l | tr -d " ") · registro: $(docker ps -aq --filter label=dojo=agentes-sandbox-registro | wc -l | tr -d " ")"'
