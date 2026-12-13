#!/usr/bin/env bash
# Revisa que la Jetson tenga lo que pide la estación. No instala nada: todo viene con JetPack 4.6 o lo dejó la estación 2
# (numpy 1.13.3 de apt y Pillow 8.4.0). ≈ 5 s. Sin sudo.
#   ssh jetson-dojo 'bash ~/dojo/camara/preparar.sh'
set -uo pipefail
export PYTHONIOENCODING=utf-8
AQUI="$(cd "$(dirname "$0")" && pwd)"
MAL=0
ok() { echo "✓ $*"; }
mal() { echo "✗ $*"; MAL=$((MAL + 1)); }
for e in nvarguscamerasrc nvvidconv nvv4l2decoder nvv4l2h264enc nvjpegenc fpsdisplaysink appsink qtdemux h264parse; do
  if gst-inspect-1.0 "$e" > /dev/null 2>&1; then ok "GStreamer: $e"; else mal "GStreamer: falta $e (viene con JetPack: ¿es una Jetson con L4T R32.7?)"; fi
done
G="$(python3 -c 'import cv2; print(cv2.__version__, [l for l in cv2.getBuildInformation().splitlines() if "GStreamer" in l][0].split()[1])' 2>&1)"
case "$G" in
  *YES*) ok "cv2 $G (con GStreamer: lector opencv)" ;;
  *) mal "cv2 sin GStreamer ($G): el de JetPack lo trae (libopencv-python); ¿un opencv-python de pip lo tapa? pip3 list 2>/dev/null | grep -i opencv. Plan B: camara.py --lector tubo" ;;
esac
python3 -c 'import numpy, PIL; print("numpy", numpy.__version__, "· Pillow", PIL.__version__)' 2>&1 | sed 's/^/✓ /' || mal "numpy o Pillow: bash ~/dojo/tensorrt/preparar.sh (estación 2)"
TRT="$(python3 -c 'import tensorrt; print(tensorrt.__version__)' 2>/dev/null)" && ok "TensorRT $TRT" || mal "python3 no encuentra tensorrt (viene con JetPack: python3-libnvinfer; estación 2)"
ENG="$(python3 -c 'import json,os,sys; print(os.path.expanduser(json.load(open(sys.argv[1])).get("engine","")))' "$AQUI/decision.json" 2>/dev/null)"
if [ -n "$ENG" ] && [ -f "$ENG" ]; then
  DICE="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["engine_sha256"])' "$AQUI/decision.json")"
  [ "$(sha256sum "$ENG" | cut -d' ' -f1)" = "$DICE" ] && ok "engine $ENG (el de decision.json)" || mal "$ENG no es el engine de decision.json: ¿lo reconstruiste? Corre la estación 2 otra vez o trae su decision.json nueva"
else
  mal "no encuentro el engine de decision.json (${ENG:-sin decision.json}): mac/llevar.sh y la estación 2"
fi
[ -f "$HOME/dojo/modelo/labels.json" ] && ok "labels.json en ~/dojo/modelo/" || mal "falta ~/dojo/modelo/labels.json (estación 2)"
if command -v systemctl > /dev/null; then
  A="$(systemctl is-active nvargus-daemon 2>&1)"
  [ "$A" = active ] && ok "nvargus-daemon activo" || mal "nvargus-daemon: $A (sudo systemctl restart nvargus-daemon)"
else
  mal "no hay systemctl: ¿es una Jetson?"
fi
[ "$MAL" = 0 ] && echo "✓ lista para la estación 3" || { echo "✗ $MAL cosa(s) por arreglar"; exit 1; }
