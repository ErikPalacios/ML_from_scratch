#!/bin/bash
# Prende la planta:  bash arranca.sh [otra-celda.st]     # si no dices cuál, la tuya: ../pipeline/plc/celda.st
# La primera vez construye la imagen: baja unos 235 MB y ocupa casi 1 GB. Después tarda unos segundos.
set -euo pipefail
cd "$(dirname "$0")"
celda=${1:-../pipeline/plc/celda.st}
[ -f "$celda" ] || { echo "no encuentro $celda. Dime cuál: bash arranca.sh ruta/a/celda.st"; exit 1; }
! grep -q "^Falta;" "$celda" || { echo "a $celda todavía le falta lo tuyo: tiene un «Falta;»"; exit 1; }
echo "Se carga $celda"
# La imagen se construye solo si falta o si cambió algo de lo que lleva adentro: la huella es un resumen de esos archivos
huella=$(cat Dockerfile $(find plc linea -type f ! -name '.*' ! -name '*.pyc' | LC_ALL=C sort) | cksum | tr ' ' -)
if [ "$(docker image inspect --format '{{index .Config.Labels "huella"}}' dojo-planta:1 2>/dev/null)" != "$huella" ]; then
    echo "Se construye la imagen"
    docker build --quiet --label "huella=$huella" --tag dojo-planta:1 . >/dev/null
fi
if [ -z "$(docker ps -aq --filter name='^dojo-planta$')" ]; then
    # SYS_ADMIN y writable-cgroups: systemd los pide para encerrar cada servicio. SYS_NICE y SYS_RESOURCE: el turno del PLC.
    # El puerto queda en 127.0.0.1: Modbus no tiene contraseña, así que nadie más de tu red debe poder llegar.
    docker run --detach --name dojo-planta --hostname planta \
        --cgroupns=private --security-opt writable-cgroups=true --tmpfs /run --tmpfs /run/lock \
        --cap-add SYS_ADMIN --cap-add SYS_NICE --cap-add SYS_RESOURCE \
        --publish 127.0.0.1:5502:502 dojo-planta:1 >/dev/null
else
    docker start dojo-planta >/dev/null
fi
for _ in $(seq 120); do
    [ "$(docker inspect --format '{{.State.Health.Status}}' dojo-planta)" = healthy ] && break
    sleep 0.5
done
# el proyecto la escribe como PROGRAM; aquí entra como FUNCTION_BLOCK, para poder conectarla desde principal.st y probarla sola
sed -e 's/^PROGRAM Celda/FUNCTION_BLOCK Celda/' -e 's/^END_PROGRAM/END_FUNCTION_BLOCK/' "$celda" | docker exec -i dojo-planta tee /tmp/celda.st >/dev/null
docker exec dojo-planta compila.sh /tmp/celda.st /opt/planta/plc/principal.st
docker exec dojo-planta carga.py
echo "El PLC contesta por Modbus TCP en 127.0.0.1, puerto 5502."
