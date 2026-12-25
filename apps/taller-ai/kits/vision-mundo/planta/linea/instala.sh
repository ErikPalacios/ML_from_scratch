#!/bin/bash
# Dentro del contenedor:  instala.sh v1 /ruta/del/kit
# Pone una versión en su propia carpeta y baja sus librerías. No cambia la que está corriendo: eso lo hace el enlace.
set -euo pipefail
nombre=$1 origen=$2 aqui=$(dirname "$(readlink -f "$0")")
base=/opt/vision-soldadura destino=$base/$1 datos=/var/lib/vision-soldadura
como_vision() { sudo -u vision env UV_CACHE_DIR=$datos/uv UV_PYTHON_INSTALL_DIR=$datos/python "$@"; }

[ ! -e "$destino" ] || { echo "$nombre ya existe: una versión instalada no se toca, usa otro nombre"; exit 1; }
cp -r "$origen" "$destino"
cp "$aqui/camara_real.py" "$destino/camara_real.py"        # aquí no hay cámara: entra la de mentiras
chown -R root:root "$destino" && chmod -R u=rwX,go=rX "$destino"
cd "$destino"
como_vision uv sync --quiet --frozen --script "$destino/planta.py"
if [ ! -e $datos/calibracion.json ]; then
    python=$(como_vision uv python find --offline --script "$destino/planta.py")
    sudo -u vision env PYTHONDONTWRITEBYTECODE=1 "$python" "$aqui/prepara_datos.py" "$destino" $datos
fi
echo "instalada: $destino"
