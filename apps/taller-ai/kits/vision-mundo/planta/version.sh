#!/bin/bash
# Maneja las versiones de tu programa en la computadora de la línea (el contenedor):
#   bash version.sh sube v1 ../mi-kit    copia la carpeta como versión v1 y baja sus librerías; no toca lo que está corriendo
#   bash version.sh usa v1               apunta el enlace «actual» a v1 y reinicia el servicio. Regresar es lo mismo, con la anterior
#   bash version.sh cual                 qué versiones hay, cuál corre y desde cuándo
#   bash version.sh bitacora             lo que ha escrito el servicio
set -euo pipefail
en() { docker exec dojo-planta "$@"; }
case "${1:-}" in
sube)
    nombre=$2 carpeta=$3
    [[ "$nombre" =~ ^[A-Za-z0-9._-]+$ && "$nombre" != actual ]] || { echo "nombre de versión no válido: $nombre"; exit 1; }
    [ -f "$carpeta/planta.py" ] && [ -f "$carpeta/planta.py.lock" ] || { echo "en $carpeta falta planta.py o planta.py.lock"; exit 1; }
    en rm -rf /tmp/sube && en mkdir -p /tmp/sube
    docker cp --quiet "$carpeta" dojo-planta:/tmp/sube/version
    en instala.sh "$nombre" /tmp/sube/version
    en rm -rf /tmp/sube ;;
usa)
    en test -d "/opt/vision-soldadura/$2" || { echo "no hay versión $2"; exit 1; }
    en ln -sfn "/opt/vision-soldadura/$2" /opt/vision-soldadura/actual
    en cp /opt/vision-soldadura/actual/despliegue/vision-soldadura.service /etc/systemd/system/
    en systemctl daemon-reload
    en systemctl enable --quiet vision-soldadura
    en systemctl restart vision-soldadura
    en systemctl is-active vision-soldadura ;;
cual)
    en ls /opt/vision-soldadura
    en readlink /opt/vision-soldadura/actual
    en systemctl show vision-soldadura -p ActiveState -p MainPID -p NRestarts -p ActiveEnterTimestamp ;;
bitacora)
    en journalctl -u vision-soldadura --no-pager -n "${2:-40}" -o short-precise ;;
*) sed -n '2,6p' "$0"; exit 1 ;;
esac
