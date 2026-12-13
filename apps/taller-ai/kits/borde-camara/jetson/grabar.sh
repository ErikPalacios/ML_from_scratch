#!/usr/bin/env bash
# Graba la banda de verdad con la cámara, en H.264 por hardware (nvv4l2h264enc), para repetir corridas idénticas sin depender
# de la luz ni de los productos de ese momento. Sin guion: con ese video no hay exactitud por producto, solo tiempos.
#   ssh jetson-dojo 'bash ~/dojo/camara/grabar.sh 30'      # 30 s → ~/dojo/camara/video/grabado.mp4
#   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente video --video ~/dojo/camara/video/grabado.mp4 --pre cpu'
# -e es necesario: al terminar manda EOS y qtmux escribe el índice del MP4. Sin él (o con Ctrl+C sin -e) el archivo no abre.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
leer() { grep -m1 "^$1=" "$AQUI/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
SEG="${1:-30}"
case "$SEG" in ''|*[!0-9]*) echo "uso: bash grabar.sh <segundos>"; exit 2 ;; esac
S="$(leer SENSOR_ID)"; W="$(leer CAP_ANCHO)"; H="$(leer CAP_ALTO)"; F="$(leer CAP_FPS)"
SAL="$AQUI/video/grabado.mp4"
mkdir -p "$AQUI/video"
echo "· grabando $SEG s ($((SEG * F)) cuadros de ${W}x$H) en $SAL"
gst-launch-1.0 -e nvarguscamerasrc sensor-id="$S" num-buffers="$((SEG * F))" \
  ! "video/x-raw(memory:NVMM), width=$W, height=$H, framerate=$F/1, format=NV12" \
  ! nvv4l2h264enc bitrate=8000000 insert-sps-pps=true iframeinterval="$F" ! h264parse ! qtmux ! filesink location="$SAL"
RC=$?
[ "$RC" = 0 ] && echo "✓ $SAL ($(du -h "$SAL" | cut -f1))" || echo "✗ gst-launch-1.0 terminó con $RC: bash ~/dojo/camara/probar-camara.sh"
exit "$RC"
