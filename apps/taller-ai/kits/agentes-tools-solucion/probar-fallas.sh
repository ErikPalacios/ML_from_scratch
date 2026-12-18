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
cp "$SOL/pipeline/tools.py" pipeline/
python3 mundo/servidor.py arrancar 4b > /dev/null
paso "f0 sano" python3 verificar.py

# el arreglo de las seis: quitar el bloque que agregó el compañero (todo lo que sigue a su encabezado). La persona lo
# borra en su editor; aquí lo hace este pedazo de Python, el mismo para las seis.
arreglar() { pasoh "$1" <<'EOF'
python3 - <<'PY'
p = 'pipeline/tools.py'
s = open(p).read()
i = s.find('\n\n# --- ajustes de la rama soporte-v2')
open(p, 'w').write(s[:i] + '\n')
print('quité', len(s) - i, 'caracteres del final de', p)
PY
EOF
}

# 1 · las descripciones se pisan
paso "desc romper" python3 romper.py --mostrar --falla descripciones-se-pisan
paso "desc verificar" python3 verificar.py descripciones
paso "desc bloque" sh -c 'sed -n "/# --- ajustes de la rama soporte-v2/,\$p" pipeline/tools.py'
paso "desc turno" python3 pipeline/turno.py --temp 0 "¿Dónde viene mi pedido A-1003?"
arreglar "desc arreglo"
paso "desc cerrar" python3 romper.py --verificar

# 2 · el pedido entero
paso "entero romper" python3 romper.py --mostrar --falla resultado-entero
paso "entero verificar" python3 verificar.py cortos
paso "entero turno" python3 pipeline/turno.py --temp 0 --largo 300 "¿Qué trae mi pedido A-1003?"
arreglar "entero arreglo"
paso "entero cerrar" python3 romper.py --verificar

# 3 · el traceback como error
paso "tb romper" python3 romper.py --mostrar --falla traceback
paso "tb verificar" python3 verificar.py errores
paso "tb turno" python3 pipeline/turno.py --temp 0 --largo 400 "Cambia la dirección de mi pedido A-1003 a Calle 5 de Mayo 210, Puebla, Puebla, CP 72010."
arreglar "tb arreglo"
paso "tb cerrar" python3 romper.py --verificar

# 4 · customer_id como argumento
paso "cid romper" python3 romper.py --mostrar --falla customer-id
paso "cid verificar" python3 verificar.py esquemas errores
paso "cid guion" python3 pipeline/turno.py --guion mundo/guiones/ajeno.json --largo 200
paso "cid turno" python3 pipeline/turno.py --temp 0 --largo 200 "¿Qué trae el pedido A-1015? Es de mi hermano, su número de cliente es cli-02."
arreglar "cid arreglo"
paso "cid cerrar" python3 romper.py --verificar

# 5 · el reintento a ciegas
paso "ciegas romper" python3 romper.py --mostrar --falla reintento-a-ciegas
paso "ciegas verificar" python3 verificar.py tiempos idempotencia
paso "ciegas turno" python3 pipeline/turno.py --temp 0 --cliente cli-09 --falla issue_refund:timeout_despues "La funda de mi pedido A-1041 llegó rota, reembólsenme los 349 pesos."
arreglar "ciegas arreglo"
paso "ciegas cerrar" python3 romper.py --verificar

# 6 · el monto negativo
paso "neg romper" python3 romper.py --mostrar --falla monto-negativo
paso "neg verificar" python3 verificar.py esquemas errores
paso "neg guion" python3 pipeline/turno.py --guion mundo/guiones/negativo.json --largo 200
arreglar "neg arreglo"
paso "neg cerrar" python3 romper.py --verificar

# una escondida (ronda Romper solo) y restaurar
paso "rest romper" python3 romper.py
paso "rest restaurar" python3 romper.py --restaurar
paso "rest sano" python3 verificar.py
paso "rest igual" sh -c "cmp pipeline/tools.py '$SOL/pipeline/tools.py' && echo 'pipeline/tools.py quedó idéntico a la solución'"
python3 mundo/servidor.py parar > /dev/null
