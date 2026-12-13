#!/usr/bin/env bash
# La banda y el enviador con la imagen de la estación 8. Es el servicio.sh de la estación 7 (~/dojo/ota/servicio.sh), sin
# tocarlo: solo le cambia la imagen (la de ~/dojo/vigila/imagen.txt) y deja su captura aquí. Mismos contenedores, mismos
# volúmenes (dojo-modelos con tus ranuras, dojo-datos con buffer.db), mismo token y receptor: lo de antes sigue igual.
#   bash ~/dojo/vigila/servicio.sh instalar    # docker rm + docker run de banda y enviador con la imagen nueva (≈ 1–2 min)
#   bash ~/dojo/vigila/servicio.sh estado|logs|quitar
#   bash ~/dojo/vigila/servicio.sh regresar    # vuelve a la imagen de la estación 7 (~/dojo/ota/imagen.txt): sin vigía
# La vigía corre DENTRO del contenedor de la banda (hijo del supervisor) y lee el /sys y /proc de la Jetson: un contenedor ve las
# zonas térmicas, la GPU y /proc/meminfo del equipo (no los de su cgroup). Por eso no hace falta nada nuevo en docker run.
set -uo pipefail
source "$(dirname "$0")/comun.sh"
ACCION="${1:-estado}"
[ -f "$OTA_DIR/servicio.sh" ] || { echo "✗ no está $OTA_DIR/servicio.sh (la estación 7)"; exit 1; }
case "$ACCION" in
  instalar)
    [ -n "$IMG" ] || { echo "✗ falta $AQUI/imagen.txt: bash ~/dojo/vigila/jalar.sh …"; exit 1; }
    DOJO_IMAGEN_COMPLETA="$IMG" DOJO_CAPTURAS="$CAPT" bash "$OTA_DIR/servicio.sh" instalar
    S="$(ls -t "$CAPT"/servicio*.txt 2>/dev/null | head -1)"
    if [ -n "$S" ]; then
      {
        echo "### vigia"
        for _ in $(seq 1 "${DOJO_ESPERA_VIGIA_S:-30}"); do
          docker exec "$CB" test -f /dev/shm/dojo-vigia.vivo 2> /dev/null && break; sleep 1
        done
        docker exec "$CB" sh -c 'cat /dev/shm/dojo-vigia.vivo 2>/dev/null || echo "sin latido del vigía"' 2>&1
        docker exec "$CB" ps -eo pid,ppid,etime,args 2>&1 | grep -E "vigia|servicio_vigila|vigia_banda" | grep -v grep
        echo "### fin"
      } >> "$S"
      sed -n '/^### vigia/,/^### fin/p' "$S" | grep -v "^### fin"
    fi ;;
  regresar)
    I7="$(cat "$OTA_DIR/imagen.txt" 2>/dev/null)"
    [ -n "$I7" ] || { echo "✗ no hay $OTA_DIR/imagen.txt"; exit 1; }
    DOJO_IMAGEN_COMPLETA="$I7" DOJO_CAPTURAS="$CAPT" bash "$OTA_DIR/servicio.sh" instalar ;;
  *)
    DOJO_IMAGEN_COMPLETA="$IMG" DOJO_CAPTURAS="$CAPT" bash "$OTA_DIR/servicio.sh" "$ACCION" ;;
esac
