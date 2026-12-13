#!/usr/bin/env bash
# Una muestra del vigía, a mano, DENTRO del contenedor de la banda (lo mismo que ve el vigía de verdad). Segundos. No guarda nada
# salvo que pidas --guardar. Deja capturas/vigia-una-vez.txt.
#   bash ~/dojo/vigila/vigia-una-vez.sh            # zonas, memoria, GPU, CPU, modo, banda, OTA, buffer, imagen y un registro
#   bash ~/dojo/vigila/vigia-una-vez.sh --guardar  # y lo guarda en buffer.db (sale con el siguiente envío)
# Si la banda no corre, lo corre en un contenedor de paso con la misma imagen y el volumen de datos (sin /dev/shm de la banda:
# sin cuentas de productos ni de imagen).
set -uo pipefail
source "$(dirname "$0")/comun.sh"
SAL="$(salida vigia-una-vez)"
{
  cabecera vigia-una-vez vigia-una-vez.sh
  echo "# dentro del contenedor $CB (lee el /sys y /proc de la Jetson)"
  T0=$(ahora)
  if [ "$(docker inspect -f '{{.State.Running}}' "$CB" 2>/dev/null)" = true ]; then
    docker exec "$CB" python3 /opt/dojo/vigila/servicio_vigila.py vigia --una-vez "$@" 2>&1; RC=$?
  else
    echo "# la banda no corre: contenedor de paso"
    docker run --rm -v "$VOL_DATOS:/datos" --entrypoint python3 "$IMG" /opt/dojo/vigila/servicio_vigila.py vigia --una-vez "$@" 2>&1; RC=$?
  fi
  echo "### codigo"
  echo "$RC"
  echo "segundos $(resta "$(ahora)" "$T0")"
  echo "### fin"
} > "$SAL" 2>&1
sed -n '/^### zonas/,/^### banda/p;/^### validar/,/^### fin/p' "$SAL" | grep -v "^### fin"
echo "→ $SAL"
