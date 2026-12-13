#!/usr/bin/env bash
# Un comando del orquestador de ranuras, con su captura. En la Jetson.
#   bash ~/dojo/ota/ota.sh estado | adoptar | instalar <paquete> | verificar <ranura> | sombra iniciar <ranura> | sombra parar
#                          | evaluar | promover [--forzar] | regresar [--motivo …] | historial | reparar
# instalar acepta la carpeta de ~/dojo/ota/entrante/<version> (o solo <version>). construir: bash ~/dojo/ota/construir.sh.
# Deja capturas/<subcomando>.txt (nunca pisa una: -2, -3…). Lo que escribe el estado lo hace ranuras.py, dentro de la imagen.
# sombra iniciar sube en caliente el tope de memoria de la banda a MEMORIA_SOMBRA_MB (docker update: el segundo engine en el
# mismo proceso); sombra parar, regresar y promover lo regresan a MEMORIA_BANDA_MB.
set -uo pipefail
source "$(dirname "$0")/comun.sh"
[ $# -ge 1 ] || { sed -n '2,8p' "$0"; exit 2; }
[ -n "$IMG" ] || { echo "✗ falta imagen.txt: bash ~/dojo/ota/jalar.sh …"; exit 1; }
SUB="$1"; shift
ARGS=("$@")
if [ "$SUB" = instalar ] && [ $# -ge 1 ]; then
  P="$1"; P="${P%/}"; P="${P##*/}"
  [ -d "$ENTRANTE/$P" ] || { echo "✗ no está $ENTRANTE/$P (en tu Mac: bash mac/llevar.sh <paquete>)"; exit 1; }
  ARGS=("/entrante/$P")
fi
NOMBRE="$SUB"; [ "$SUB" = sombra ] && NOMBRE="sombra-${1:-}"
SAL="$(salida "$NOMBRE")"
memoria() {
  local mb="$1"
  docker inspect "$CB" > /dev/null 2>&1 || return 0
  echo "### memoria_banda"
  echo "docker update --memory ${mb}m --memory-swap $((mb * 2))m $CB"
  docker update --memory "${mb}m" --memory-swap "$((mb * 2))m" "$CB" > /dev/null 2>&1 && echo "tope ${mb} MB" || echo "✗ docker update falló"
}
{
  cabecera "$NOMBRE" ota.sh
  echo "### comando"
  echo "ranuras.py $SUB ${ARGS[*]:-}"
  T0=$(ahora)
  ota "$SUB" ${ARGS[@]+"${ARGS[@]}"} 2>&1; RC=$?
  echo "### codigo"
  echo "$RC"
  echo "segundos $(resta "$(ahora)" "$T0")"
  if [ "$RC" = 0 ]; then
    case "$SUB $*" in
      "sombra iniciar"*) memoria "$(val MEMORIA_SOMBRA_MB)" ;;
      "sombra parar"*|promover*|regresar*) memoria "$(val MEMORIA_BANDA_MB)" ;;
    esac
  fi
  echo "### fin"
} > "$SAL" 2>&1
grep -vE "^#|^$" "$SAL" | grep -vE "^### (comando|fin)" | tail -25
echo "→ $SAL"
grep -q "^### codigo" "$SAL" && [ "$(sed -n '/^### codigo/{n;p;}' "$SAL")" = 0 ]
