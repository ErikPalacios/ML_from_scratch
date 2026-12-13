#!/usr/bin/env bash
# Los tres arranques de la estación 5, en la Jetson. El primero tarda MINUTOS (construye el engine); ≈ 10–15 min en total.
#   bash ~/dojo/contenedor/arranques.sh [--segundos 20]
#   1. arranque-1            con el volumen dojo-motores VACÍO (lo borra y lo crea): arranque.py construye el engine y lo guarda
#   2. arranque-2            el mismo docker run: el engine ya está en el volumen → lo reusa (segundos)
#   3. arranque-sin-runtime  sin --runtime nvidia: no llega ni CUDA ni TensorRT ni la GPU → «### alto», código 3
# Cada uno deja capturas/<nombre>.txt (correr.sh) con su tiempo. El volumen vacío es a propósito: así se mide el primer arranque
# de una Jetson nueva. Si ya tenías un engine ahí, se vuelve a construir (no se pierde nada más).
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
val() { grep -E "^$1=" "$AQUI/caso.env" | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//'; }
VOL="$(val VOLUMEN)"; SEG=20
while [ $# -gt 0 ]; do case "$1" in --segundos) SEG="$2"; shift 2;; *) echo "✗ no conozco $1"; exit 2;; esac; done
docker rm -f "$(val CONTENEDOR)" > /dev/null 2>&1
echo "== vaciando el volumen $VOL (el engine de antes se vuelve a construir)"
docker volume rm "$VOL" > /dev/null 2>&1; docker volume create "$VOL" > /dev/null
echo "== 1/3 arranque-1: construye el engine (minutos)"
bash "$AQUI/correr.sh" --nombre arranque-1 --segundos "$SEG" --medir
echo "== 2/3 arranque-2: lo reusa"
bash "$AQUI/correr.sh" --nombre arranque-2 --segundos "$SEG" --medir
echo "== 3/3 arranque-sin-runtime: debe parar con ### alto (código 3)"
bash "$AQUI/correr.sh" --nombre arranque-sin-runtime --segundos "$SEG" --sin-runtime
echo "✓ capturas/arranque-1.txt, arranque-2.txt, arranque-sin-runtime.txt"
