#!/usr/bin/env bash
# Corre un comando en tu Mac dentro de un contenedor como la Jetson: Ubuntu 18.04 de ARM con Python 3.6.9, numpy 1.13.3 de
# apt y Pillow 8.4.0 en --user (lo mismo que instala jetson/preparar.sh). Para probar lo de jetson/ antes de llevarlo.
# La primera vez arma la imagen (≈ 1 min y ≈ 280 MB); después, segundos. Necesita Docker.
#   bash mac/contenedor.sh python3 /jetson/onnx_info.py --help
#   bash mac/contenedor.sh --dojo /tmp/dojo-prueba python3 /mac/sesgo.py /root/dojo
# Monta jetson/ en /jetson y mac/ en /mac, de solo lectura; con --dojo, esa carpeta (la que arma llevar.sh --local) en
# /root/dojo. No hay TensorRT ni GPU: lo que los necesita dice que no los encuentra.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
IMG=dojo-jetson-py36:jp46
DOJO=""
if [ "${1:-}" = "--dojo" ]; then DOJO="$(cd "${2:?--dojo pide una carpeta}" && pwd)"; shift 2; fi
[ $# -gt 0 ] || { echo "uso: bash mac/contenedor.sh [--dojo DIR] <comando…>"; exit 2; }
if ! docker image inspect "$IMG" > /dev/null 2>&1; then
  echo "== armando la imagen $IMG (una vez, ≈ 1 min)" >&2
  docker build -q -t "$IMG" - > /dev/null <<'DOCKER'
FROM ubuntu:18.04
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends python3 python3-pip python3-numpy > /dev/null \
 && python3 -m pip install -q --user --upgrade pip==21.3.1 && python3 -m pip install -q --user Pillow==8.4.0
DOCKER
fi
ARGS=(--rm -e LANG=C.UTF-8 -e PYTHONIOENCODING=utf-8 -v "$KIT/jetson:/jetson:ro" -v "$KIT/mac:/mac:ro")
[ -n "$DOJO" ] && ARGS+=(-v "$DOJO:/root/dojo:ro")
exec docker run "${ARGS[@]}" "$IMG" "$@"
