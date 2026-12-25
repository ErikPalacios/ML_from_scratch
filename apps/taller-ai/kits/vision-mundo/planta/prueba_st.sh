#!/bin/bash
# Prueba la lógica del PLC con el compilador, sin correrla en tiempo real:  bash prueba_st.sh [otra-celda.st]     # si no dices cuál, la tuya
set -euo pipefail
cd "$(dirname "$0")"
celda=${1:-../pipeline/plc/celda.st}
[ -f "$celda" ] || { echo "no encuentro $celda. Dime cuál: bash prueba_st.sh ruta/a/celda.st"; exit 1; }
! grep -q "^Falta;" "$celda" || { echo "a $celda todavía le falta lo tuyo: tiene un «Falta;»"; exit 1; }
echo "Se prueba $celda"
# el proyecto la escribe como PROGRAM; aquí entra como FUNCTION_BLOCK, para poder conectarla desde principal.st y probarla sola
sed -e 's/^PROGRAM Celda/FUNCTION_BLOCK Celda/' -e 's/^END_PROGRAM/END_FUNCTION_BLOCK/' "$celda" | docker exec -i dojo-planta tee /tmp/celda.st >/dev/null
docker cp --quiet plc/prueba_celda.st dojo-planta:/tmp/prueba_celda.st
docker exec dojo-planta strucpp /tmp/celda.st --test /tmp/prueba_celda.st
