#!/usr/bin/env bash
# La cámara en vivo hacia tu Mac, sin Python: H.264 por hardware empacado en RTP sobre UDP. Para enfocar y acomodar la cámara
# sobre la banda. En la Mac: bash mac/ver-stream.sh (ffplay con mundo/camara.sdp). Ctrl+C para parar.
#   ssh -t jetson-dojo 'bash ~/dojo/camara/stream.sh 192.168.1.50'     # la IP de tu Mac (ipconfig getifaddr en0)
# idrinterval=F pone un cuadro clave completo (IDR) cada segundo (sin eso, uno cada 256 cuadros, ≈ 8.5 s); insert-sps-pps=true
# y config-interval=1 repiten la descripción del video (SPS/PPS) antes de cada uno: ffplay puede engancharse aunque empiece
# después, en ≈ 1 s. Solo en tu red: UDP sin cifrar.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
leer() { grep -m1 "^$1=" "$AQUI/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
MAC="${1:-}"
[ -n "$MAC" ] || { echo "uso: bash stream.sh <IP de tu Mac>   (en la Mac: ipconfig getifaddr en0)"; exit 2; }
S="$(leer SENSOR_ID)"; W="$(leer CAP_ANCHO)"; H="$(leer CAP_ALTO)"; F="$(leer CAP_FPS)"; P="$(leer RTP_PUERTO)"; FL="$(leer CAP_FLIP)"
echo "· $W x $H a $F FPS → udp://$MAC:$P (en la Mac: bash mac/ver-stream.sh). Ctrl+C para parar."
exec gst-launch-1.0 -e nvarguscamerasrc sensor-id="$S" \
  ! "video/x-raw(memory:NVMM), width=$W, height=$H, framerate=$F/1, format=NV12" ! nvvidconv flip-method="$FL" \
  ! "video/x-raw(memory:NVMM), format=NV12" ! nvv4l2h264enc bitrate=4000000 idrinterval="$F" insert-sps-pps=true iframeinterval="$F" \
  ! h264parse ! rtph264pay config-interval=1 pt=96 ! udpsink host="$MAC" port="$P" sync=false
