#!/usr/bin/env bash
# Arma la Jetson falsa de la solución en <carpeta> (no viaja en el zip; nada de lo que sale de ella es una medición):
#   <carpeta>/lib/libcudart.so.10.2       la cudart de mentira (cudart_falsa.c compilada para linux/arm64 en un ubuntu:18.04)
#   <carpeta>/tensorrt/                   el tensorrt de mentira (la API de 8.2 que usan arranque.py y motor.py)
#   <carpeta>/dev/{nvhost-ctrl-gpu,…}     archivos vacíos que se montan donde la Jetson tiene sus dispositivos
# Y FALSA_ARGS: lo que se le agrega a docker run para «montar la GPU» como lo haría --runtime nvidia.
#   bash falsa/hacer.sh <carpeta>
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
D="${1:?uso: bash falsa/hacer.sh <carpeta>}"; mkdir -p "$D/lib" "$D/dev"; D="$(cd "$D" && pwd)"
if [ ! -f "$D/lib/libcudart.so.10.2" ]; then
  docker image inspect dojo-b5-gcc:18.04 > /dev/null 2>&1 || docker build -q -t dojo-b5-gcc:18.04 - > /dev/null <<'DOCKER'
FROM ubuntu:18.04
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends gcc libc6-dev > /dev/null && rm -rf /var/lib/apt/lists/*
DOCKER
  docker run --rm --platform linux/arm64 -v "$AQUI:/src:ro" -v "$D/lib:/out" dojo-b5-gcc:18.04 gcc -shared -fPIC -O2 -o /out/libcudart.so.10.2 /src/cudart_falsa.c
fi
rm -rf "$D/tensorrt"; cp -R "$AQUI/tensorrt" "$D/tensorrt"
for d in nvhost-ctrl-gpu nvhost-gpu nvhost-as-gpu nvmap; do : > "$D/dev/$d"; done
echo "✓ Jetson falsa en $D: $(file -b "$D/lib/libcudart.so.10.2" | cut -d, -f1-2)"
