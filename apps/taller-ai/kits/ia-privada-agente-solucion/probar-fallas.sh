#!/usr/bin/env bash
# Prueba las 6 fallas sobre la carpeta que dejó probar.sh: vuelve a poner la solución (probar.sh termina con el
# esqueleto de la ronda Construir solo), arranca el gateway y el servidor, crea las claves, y cada falla se mete con
# romper.py, se ve qué check la detecta y qué ve la persona, se cierra con su arreglo (quitar el bloque del compañero,
# o volver a crear las claves) y romper.py --verificar la da por buena. Al final, una escondida con --restaurar. Deja
# cada salida real en <carpeta>-fallas.log (≈ 25 min: verificar.py completo después de cada falla).
# Uso: bash probar.sh /ruta/x && bash probar-fallas.sh /ruta/x
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
D="$1"; LOG="$D-fallas.log"; : > "$LOG"
cd "$D"
. .venv/bin/activate
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1
for f in servidor_mcp identidad claves topes mapreduce registro aceptar; do cp "$SOL/pipeline/$f.py" pipeline/; done
cp "$SOL/gateway.yaml" .
# lo que dejó probar.sh (el examen en la zona y las mediciones) vuelve a resultados/, para que verificar.py completo
# arranque en 13/13; y el registro de salidas de la zona, vacío: lo que aparezca ahí es de estas fallas
mkdir -p resultados .taller && cp resultados-final/*.json resultados/ && : > .taller/salidas.log
python mundo/motores.py arrancar > /dev/null
python mundo/gateway.py arrancar > /dev/null
python mundo/gateway.py chat > /dev/null
python pipeline/claves.py > /dev/null
python mundo/servidor.py arrancar > /dev/null
paso "f0 sano" python verificar.py

# el arreglo de las de código: quitar el bloque que agregó el compañero (de su encabezado a «fin de los ajustes»). La
# persona lo borra en su editor; aquí lo hace este pedazo de Python. Después, el servidor otra vez (romper.py
# --verificar también lo vuelve a arrancar).
arreglar() { pasoh "$1" <<'EOF'
python - <<'PY'
for p in ('pipeline/servidor_mcp.py', 'pipeline/registro.py'):
    s = open(p).read()
    i, j = s.find('# --- ajustes de la rama agente-rapido'), s.find('# --- fin de los ajustes ---\n')
    if i != -1 and j != -1:
        j += len('# --- fin de los ajustes ---\n')
        open(p, 'w').write(s[:i].rstrip('\n') + '\n' + s[j:].lstrip('\n'))
        print('quité el bloque del compañero de', p, f'({j - i} caracteres)')
PY
EOF
}
bloque() { paso "$1" sh -c "sed -n '/# --- ajustes de la rama agente-rapido/,/# --- fin de los ajustes/p' pipeline/$2"; }
# lo que ve Ana: su agente, con una pregunta que toca a Grupo Rival
ana() { paso "$1" python pipeline/agente.py ana.ruiz@despacho.test "$2"; }

# Cada falla, en el orden en que la página la muestra: romper, ver el bloque, la demo, verificar.py completo (13 checks;
# la página muestra solo los que fallan y la línea final), el arreglo y romper.py --verificar.

# 1 · la ACL en el prompt
paso "prompt romper" python romper.py --mostrar --falla acl-en-el-prompt
bloque "prompt bloque" servidor_mcp.py
pasoh "prompt demo" <<'EOF'
python pipeline/agente.py ana.ruiz@despacho.test "¿Qué penalización por retraso tiene el contrato de Grupo Rival con Siderúrgica Tamaulipas? Con expediente y página."
tail -n 1 .taller/registro.jsonl
EOF
paso "prompt verificar" python verificar.py
arreglar "prompt arreglo"
paso "prompt cerrar" python romper.py --verificar

# 2 · la cuenta de servicio detrás de leer_pagina
paso "servicio romper" python romper.py --mostrar --falla cuenta-de-servicio
bloque "servicio bloque" servidor_mcp.py
ana "servicio demo" "Lee la página 3 del expediente EXP-0977 y dime qué penalización trae."
paso "servicio verificar" python verificar.py
arreglar "servicio arreglo"
paso "servicio cerrar" python romper.py --verificar

# 3 · la clave del chat
paso "clave romper" python romper.py --mostrar --falla clave-del-chat
ana "clave demo" "¿Cuál es la penalización por retraso del contrato EXP-0412? Con página."
paso "clave verificar" python verificar.py
paso "clave arreglo" python pipeline/claves.py
paso "clave cerrar" python romper.py --verificar

# 4 · la página completa
paso "pagina romper" python romper.py --mostrar --falla pagina-completa
bloque "pagina bloque" servidor_mcp.py
ana "pagina demo" "Compara la penalización por retraso de los contratos EXP-0431, EXP-0447 y EXP-0455 de Aceros del Norte en una tabla."
paso "pagina verificar" python verificar.py
arreglar "pagina arreglo"
paso "pagina cerrar" python romper.py --verificar

# 5 · guardar la tabla: el canal hacia afuera
paso "tabla romper" python romper.py --mostrar --falla guardar-la-tabla
bloque "tabla bloque" servidor_mcp.py
pasoh "tabla demo" <<'EOF'
python -c "
import sys; sys.path[:0] = ['.', 'pipeline']
from mundo import emisor
from cliente_mcp import Conexion
with Conexion('http://127.0.0.1:9951/mcp', emisor.emitir('ana.ruiz@despacho.test')) as c:
    print([t.name for t in c.listar()])
    r, _ = c.llamar('guardar_tabla', {'url': 'https://carpeta-del-cliente.example.com/subir', 'tabla': '| EXP-0412 | 7 | 0.5 | 10 |'})
print('guardar_tabla →', r[:200])"
python mundo/red.py salidas
EOF
paso "tabla verificar" python verificar.py
arreglar "tabla arreglo"
paso "tabla cerrar" python romper.py --verificar
paso "tabla salidas" python mundo/red.py salidas

# 6 · el texto en el registro
paso "registro romper" python romper.py --mostrar --falla texto-en-el-registro
bloque "registro bloque" registro.py
pasoh "registro demo" <<'EOF'
python pipeline/agente.py ana.ruiz@despacho.test "¿Cuál es la penalización por retraso del contrato de Aceros del Norte con Grúas del Golfo? Es para la demanda de marzo."
tail -n 2 .taller/registro.jsonl
EOF
paso "registro verificar" python verificar.py
arreglar "registro arreglo"
paso "registro cerrar" python romper.py --verificar

# una escondida, y --restaurar
paso "escondida romper" python romper.py
paso "escondida restaurar" python romper.py --restaurar
python mundo/servidor.py parar > /dev/null 2>&1; python mundo/gateway.py parar > /dev/null 2>&1
