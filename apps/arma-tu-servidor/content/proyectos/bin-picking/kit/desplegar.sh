#!/bin/bash
# Cambiar de versión sin borrar la anterior: «actual» es solo un enlace. Regresar tarda lo que un reinicio.
#   ./desplegar.sh 2027-01-15        pone esa versión
#   ./desplegar.sh volver            regresa a la de antes
set -euo pipefail
cd "${RAIZ:-/opt/bin-picking}"
antes=$(readlink actual || true)
if [ "$1" = volver ]; then
  nueva=$(cat anterior)
else
  nueva=versiones/$1
  (cd "$nueva" && uv run prueba.py)          # si la prueba no pasa en ESTA compu, no se cambia nada
fi

poner() {                                    # mueve el enlace, reinicia y espera hasta un minuto a que conteste sin fallas
  ln -sfn "$1" actual
  sudo systemctl restart bin-picking
  for _ in $(seq 30); do
    sleep "${PAUSA:-2}"
    if curl -fsS http://127.0.0.1:9108/metrics 2>/dev/null | grep -q '^vision_fallas 0$'; then return 0; fi
  done
  return 1
}

if ! poner "$nueva"; then
  echo "$nueva no contestó bien en un minuto" >&2
  if [ -n "$antes" ] && [ "$antes" != "$nueva" ]; then
    poner "$antes" && echo "quedó otra vez $antes" >&2 || echo "tampoco arranca $antes: revisa la cámara y el registro" >&2
  fi
  exit 1
fi
if [ -n "$antes" ] && [ "$antes" != "$nueva" ]; then echo "$antes" > anterior; fi     # repetir la misma no borra el regreso
echo "quedó $nueva; ahora corre 20 piezas con la caja maestra antes de soltar la línea"
