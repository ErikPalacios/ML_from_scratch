#!/usr/bin/env bash
# Marca en una captura el rato en que CAMBIAS LA LUZ de la banda a mano (apagar una lámpara, tapar la mitad, una luz de color),
# con una muestra del vigía antes y otra después. Deja capturas/cambiar-luz.txt. Lo que cambie la luz lo haces tú.
#   bash ~/dojo/vigila/cambiar-luz.sh          # te dice cuándo, espera tu Enter al cambiarla y al regresarla
# El vigía no se entera de que «es una prueba»: mide lo mismo de siempre. En tu Mac, el drift de brillo de esa hora debería
# pasar PSI_ALERTA (y ImagenesCambiaron disparar si dura más que su «for»), y huecos.py no ver nada (la banda nunca paró).
set -uo pipefail
source "$(dirname "$0")/comun.sh"
SAL="$(salida cambiar-luz)"
medida() { docker exec "$CB" python3 /opt/dojo/vigila/servicio_vigila.py vigia --una-vez 2>&1 | sed -n '/^### imagen/,/^### registro/p' | grep -v "^### registro"; }
{
  cabecera cambiar-luz cambiar-luz.sh
  echo "### antes"
  medida
} > "$SAL" 2>&1
echo "Cambia la luz ahora y presiona Enter (deja pasar al menos 15–20 min con la luz cambiada)."
read -r _
echo "luz_cambiada $(fecha) epoch $(date +%s)" >> "$SAL"
echo "Cuando la regreses a como estaba, presiona Enter."
read -r _
{
  echo "luz_normal $(fecha) epoch $(date +%s)"
  echo "### despues"
  medida
  echo "### fin"
} >> "$SAL" 2>&1
grep -E "^luz_" "$SAL"
echo "→ $SAL"
