#!/usr/bin/env bash
# Corre un comando en tu Mac dentro de un contenedor como la Jetson: Ubuntu 18.04 de ARM con Python 3.6.9, numpy 1.13.3 de apt,
# Pillow 8.4.0 y GStreamer 1.14.5 en software (la misma imagen de la estación 3, dojo-camara-py36:jp46). Para probar jetson/ con
# el Python de la Jetson. No hay GPU, ni TensorRT, ni tegrastats, ni nvpmodel, ni cámara: lo que los pide corre con --falso o
# --simular, o dice que no los encuentra.
# La primera vez arma la imagen (≈ 1–2 min y ≈ 600 MB); después, segundos. Necesita Docker.
#   bash mac/contenedor.sh python3 /jetson/registrar.py --help
#   bash mac/contenedor.sh --memoria 512m python3 /jetson/presion.py 1024 --config contenedor --reserva 100
#   bash mac/contenedor.sh --dojo /tmp/dojo bash /root/dojo/memoria/swap.sh ver --simular
# Monta jetson/ en /jetson y caso.env en /caso.env (de solo lectura); con --dojo, esa carpeta (la que arma llevar.sh --local)
# en /root/dojo. Con --memoria, el límite de memoria del contenedor (docker run --memory): lo que verá la estación 5.
# Pone DOJO_GST=software (las cadenas de la estación 3 usan videotestsrc en lugar de la cámara).
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
IMG=dojo-camara-py36:jp46
DOJO=""; MEM=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dojo) DOJO="$(cd "${2:?--dojo pide una carpeta}" && pwd)"; shift 2 ;;
    --memoria) MEM="${2:?--memoria pide un tamaño, como 512m}"; shift 2 ;;
    *) break ;;
  esac
done
[ $# -gt 0 ] || { echo "uso: bash mac/contenedor.sh [--dojo DIR] [--memoria 512m] <comando…>"; exit 2; }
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
ARGS=(--rm -e DOJO_GST=software -v "$KIT/jetson:/jetson:ro" -v "$KIT/caso.env:/caso.env:ro")
[ -n "$DOJO" ] && ARGS+=(-v "$DOJO:/root/dojo")
[ -n "$MEM" ] && ARGS+=(--memory "$MEM")
for v in DOJO_CAMARA DOJO_THERMAL DOJO_FAN; do [ -n "${!v:-}" ] && ARGS+=(-e "$v=${!v}"); done
exec docker run "${ARGS[@]}" "$IMG" "$@"
