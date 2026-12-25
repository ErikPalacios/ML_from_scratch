#!/bin/bash
# Prueba la lógica del PLC con el compilador, sin correrla en tiempo real:  bash prueba_st.sh [tu-celda.st]
set -euo pipefail
cd "$(dirname "$0")"
# el proyecto la escribe como PROGRAM; aquí entra como FUNCTION_BLOCK, para poder conectarla desde principal.st y probarla sola
sed -e 's/^PROGRAM Celda/FUNCTION_BLOCK Celda/' -e 's/^END_PROGRAM/END_FUNCTION_BLOCK/' "${1:-plc/celda.st}" | docker exec -i dojo-planta tee /tmp/celda.st >/dev/null
docker cp --quiet plc/prueba_celda.st dojo-planta:/tmp/prueba_celda.st
docker exec dojo-planta strucpp /tmp/celda.st --test /tmp/prueba_celda.st
