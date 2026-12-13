#!/usr/bin/env bash
# La prueba de la cámara, sin Python: ¿la ve el sistema?, ¿está vivo nvargus-daemon?, una foto, cuántos FPS da sola, y el
# cv2 que importa Python (¿con GStreamer?). ≈ 30 s. Sin sudo. Deja ~/dojo/camara/capturas/probar-camara.txt y la foto en
# ~/dojo/camara/capturas/prueba.jpg (tráela con mac/traer.sh).
#   ssh jetson-dojo 'bash ~/dojo/camara/probar-camara.sh'
# nvarguscamerasrc habla con nvargus-daemon (el servicio de Argus, la cámara de NVIDIA con su ISP). Si otro proceso tiene la
# cámara, o el daemon quedó colgado, sale «Failed to create CaptureSession»: el arreglo de los foros de NVIDIA es
# sudo systemctl restart nvargus-daemon (a veces dos veces, o reiniciar la Nano). Cada gst-launch-1.0 lleva -e: al terminar
# manda EOS (fin del stream) y la cadena se cierra en orden.
set -uo pipefail
export PYTHONIOENCODING=utf-8
AQUI="$(cd "$(dirname "$0")" && pwd)"
leer() { grep -m1 "^$1=" "$AQUI/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
S="$(leer SENSOR_ID)"; W="$(leer CAP_ANCHO)"; H="$(leer CAP_ALTO)"; F="$(leer CAP_FPS)"; FL="$(leer CAP_FLIP)"
CAPS="video/x-raw(memory:NVMM), width=$W, height=$H, framerate=$F/1, format=NV12"
SAL="$AQUI/capturas/probar-camara.txt"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
mkdir -p "$AQUI/capturas"

capturar() {
  echo "# probar-camara | probar-camara.sh v1 | $(date -Iseconds) | host $(hostname)"
  echo
  echo "### l4t"
  head -1 /etc/nv_tegra_release 2>/dev/null || echo "(sin /etc/nv_tegra_release: no es una Jetson)"
  echo "### video"
  ls -l /dev/video* 2>&1
  echo "### dmesg"
  dmesg 2>/dev/null | grep -i imx219 | tail -5 || true
  dmesg >/dev/null 2>&1 || echo "(dmesg pide permisos: sudo dmesg | grep -i imx219)"
  echo "### nvargus"
  if command -v systemctl > /dev/null; then echo "activo $(systemctl is-active nvargus-daemon 2>&1)"; else echo "activo sin-systemctl"; fi
  journalctl -u nvargus-daemon -n 10 --no-pager 2>&1 | tail -10
  echo "### gst-inspect"
  gst-inspect-1.0 nvarguscamerasrc 2>&1 | sed -n '1,12p'
  echo "### foto"
  # 30 cuadros y se queda el último: los primeros salen oscuros mientras Argus ajusta la exposición. nvvidconv voltea como
  # CAP_FLIP (así la foto sale como la verá camara.py) y da I420 en NVMM, la entrada del ejemplo de nvjpegenc de la guía de L4T.
  echo "gst-launch-1.0 -e nvarguscamerasrc sensor-id=$S num-buffers=30 ! '$CAPS' ! nvvidconv flip-method=$FL ! 'video/x-raw(memory:NVMM), format=I420' ! nvjpegenc ! multifilesink location=$TMP/f-%02d.jpg"
  timeout 30 gst-launch-1.0 -e nvarguscamerasrc sensor-id="$S" num-buffers=30 ! "$CAPS" ! nvvidconv flip-method="$FL" \
    ! 'video/x-raw(memory:NVMM), format=I420' ! nvjpegenc ! multifilesink location="$TMP/f-%02d.jpg" 2>&1
  echo "codigo $?"
  ULT="$(ls "$TMP"/f-*.jpg 2>/dev/null | tail -1)"
  if [ -n "$ULT" ]; then cp "$ULT" "$AQUI/capturas/prueba.jpg"; echo "foto $(ls "$TMP"/f-*.jpg | wc -l) cuadros · prueba.jpg $(stat -c %s "$ULT") bytes"; else echo "foto ninguna"; fi
  echo "### fps"
  # La cámara sola, sin Python: 300 cuadros a fakesink. fpsdisplaysink escribe cada 0.5 s «rendered: N, dropped: M, current: X, average: Y».
  echo "gst-launch-1.0 -v -e nvarguscamerasrc sensor-id=$S num-buffers=300 ! '$CAPS' ! fpsdisplaysink video-sink=fakesink text-overlay=false sync=false"
  timeout 40 gst-launch-1.0 -v -e nvarguscamerasrc sensor-id="$S" num-buffers=300 ! "$CAPS" ! fpsdisplaysink video-sink=fakesink text-overlay=false sync=false \
    > "$TMP/fps.txt" 2>&1
  echo "codigo $?"
  grep -v '^/GstPipeline.*caps = ' "$TMP/fps.txt" | grep -v '^$' | tail -40
  echo "### opencv"
  python3 -c 'import cv2; print("cv2", cv2.__version__, cv2.__file__); print(" ".join([l for l in cv2.getBuildInformation().splitlines() if "GStreamer" in l][0].split()))' 2>&1
  echo "### fin"
}
capturar > "$SAL" 2>&1
grep -E "^activo|GST_ARGUS: [0-9]+ x|Failed|Error|No cameras|^foto|average:|^cv2|GStreamer:" "$SAL" | tail -14 | cut -c1-160
echo "→ $SAL"
