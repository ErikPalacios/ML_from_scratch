#!/usr/bin/env bash
# Jala la imagen de la estación 6 de TU registro (el de tu Mac, el de la estación 5) y le pone su nombre de siempre. Segundos:
# las capas de la estación 5 ya están aquí («Already exists»); solo baja la capa nueva. Deja capturas/jalar.txt e imagen.txt.
#   bash ~/dojo/offline/jalar.sh <ip-de-tu-mac>:5005/dojo/banda-offline:<huella>
# (El registro ya está en «insecure-registries» desde la estación 5: jetson/daemon_json.py de esa estación.)
set -uo pipefail
source "$(dirname "$0")/comun.sh"
REF="${1:?uso: bash jalar.sh <ip-de-tu-mac>:5005/dojo/banda-offline:<huella>}"
LOCAL="$(val IMAGEN):${REF##*:}"
SAL="$(salida jalar)"
{
  cabecera jalar jalar.sh
  echo "### pull"
  echo "docker pull $REF"
  T0=$(ahora)
  docker pull "$REF" 2>&1 | grep -vE "Waiting|Downloading|Extracting|Verifying|Pulling fs layer"; RC=${PIPESTATUS[0]}
  T1=$(ahora)
  echo "codigo $RC"
  echo "segundos $(resta "$T1" "$T0")"
  echo "### imagen"
  docker tag "$REF" "$LOCAL" 2>&1 && echo "etiqueta $LOCAL"
  docker image inspect -f 'id {{.Id}}{{"\n"}}arquitectura {{.Os}}/{{.Architecture}}{{"\n"}}bytes {{.Size}}' "$LOCAL" 2>&1
  echo "### fin"
} > "$SAL" 2>&1
grep -q "^codigo 0" "$SAL" && echo "$LOCAL" > "$AQUI/imagen.txt"
grep -cE "Already exists" "$SAL" | sed 's/^/capas que ya estaban: /'
grep -E "^(codigo|segundos|etiqueta) " "$SAL" | tr '\n' ' '; echo
echo "→ $SAL"
grep -q "^codigo 0" "$SAL"
