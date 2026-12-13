#!/usr/bin/env bash
# Corre un comando en tu Mac dentro de un contenedor como la Jetson: Ubuntu 18.04 de ARM con Python 3.6.9, numpy 1.13.3 de apt,
# Pillow 8.4.0 (lo de la estación 2), GStreamer 1.14.5 con los plugins de software (base, good, bad y libav) y el python3-opencv
# de Ubuntu 18.04. OJO: ese OpenCV es el 3.2 y viene SIN GStreamer (cv2.getBuildInformation() dice «GStreamer: NO»); el de
# JetPack (4.1.1) sí lo trae. Por eso en el contenedor camara.py se corre con --lector tubo.
# La primera vez arma la imagen (≈ 1–2 min y ≈ 600 MB); después, segundos. Necesita Docker.
#   bash mac/contenedor.sh python3 /jetson/gst.py --probar
#   bash mac/contenedor.sh --dojo /tmp/dojo-prueba python3 /jetson/camara.py --info
# Monta jetson/ en /jetson, mac/ en /mac y caso.env en /caso.env (gst.py lo busca una carpeta arriba), de solo lectura; con --dojo, esa carpeta (la que arma llevar.sh --local) en
# /root/dojo. Pone DOJO_GST=software: las cadenas cambian los elementos de NVIDIA por los de software. No hay TensorRT, ni GPU,
# ni cámara: lo que los necesita dice que no los encuentra.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
IMG=dojo-camara-py36:jp46
DOJO=""
if [ "${1:-}" = "--dojo" ]; then DOJO="$(cd "${2:?--dojo pide una carpeta}" && pwd)"; shift 2; fi
[ $# -gt 0 ] || { echo "uso: bash mac/contenedor.sh [--dojo DIR] <comando…>"; exit 2; }
if ! docker image inspect "$IMG" > /dev/null 2>&1; then
  echo "== armando la imagen $IMG (una vez, ≈ 1–2 min)" >&2
  docker build -q -t "$IMG" - > /dev/null <<'DOCKER'
FROM ubuntu:18.04
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
      python3 python3-pip python3-numpy python3-opencv \
      gstreamer1.0-tools gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-libav > /dev/null \
 && python3 -m pip install -q --user --upgrade pip==21.3.1 && python3 -m pip install -q --user Pillow==8.4.0
ENV LANG=C.UTF-8 PYTHONIOENCODING=utf-8
DOCKER
fi
ARGS=(--rm -e DOJO_GST=software -v "$KIT/jetson:/jetson:ro" -v "$KIT/mac:/mac:ro" -v "$KIT/caso.env:/caso.env:ro")
[ -n "$DOJO" ] && ARGS+=(-v "$DOJO:/root/dojo")
exec docker run "${ARGS[@]}" "$IMG" "$@"
