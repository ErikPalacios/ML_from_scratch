#!/usr/bin/env bash
# Prueba los scripts de jetson/ en un Ubuntu 18.04 de ARM (Python 3.6.9, el de JetPack 4.6) con Docker, en esta Mac.
# Instala lo mismo que preparar.sh (numpy de apt, pip 21.3.1 y Pillow 8.4.0 en --user) en una imagen local, y corre los
# scripts contra una carpeta ~/dojo de mentira (la que arma mac/llevar.sh --local), con la Jetson falsa de jetson_falsa.py
# (TensorRT y CUDA de mentira). Prueba que corran en 3.6 y la forma de lo que escriben; no mide nada.
#   bash probar-jetson.sh <carpeta ~/dojo armada con llevar.sh --local>
# Si docker pull se queda colgado: DOCKER_CONFIG=<carpeta con un config.json que diga {}> bash probar-jetson.sh …
set -euo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../borde-tensorrt"
DOJO="$(cd "${1:?uso: bash probar-jetson.sh <carpeta dojo>}" && pwd)"
IMG=dojo-b2-jetpack46-py36:prueba
if ! docker image inspect "$IMG" >/dev/null 2>&1; then
  docker build -q -t "$IMG" - <<'DOCKER'
FROM ubuntu:18.04
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends python3 python3-pip python3-numpy >/dev/null \
 && python3 -m pip install -q --user --upgrade pip==21.3.1 && python3 -m pip install -q --user Pillow==8.4.0
ENV PYTHONIOENCODING=utf-8
DOCKER
fi
mkdir -p "$DOJO/tensorrt" "$DOJO/motores"
cp "$KIT"/jetson/*.py "$KIT"/jetson/*.sh "$KIT/caso.env" "$DOJO/tensorrt/"
printf 'FALSO engine de mentira\n' > "$DOJO/motores/resnet50-fp32.engine"
printf 'FALSO engine de mentira\n' > "$DOJO/motores/resnet50-fp16.engine"
printf 'un engine de otra versión\n' > "$DOJO/motores/resnet50-int8.engine"
FOTO="$(sed -n 2p "$DOJO/fotos/indice.csv" | cut -d, -f1)"
docker run --rm -v "$DOJO:/root/dojo" -v "$SOL/jetson_falsa.py:/prueba/jetson_falsa.py:ro" "$IMG" bash -c "
set -u
cd /root/dojo/tensorrt
echo '### py36 versiones'; python3 -c 'import sys, numpy, PIL; print(sys.version.split()[0], numpy.__version__, PIL.__version__)'
echo '### onnx_info'; python3 onnx_info.py --max 13 ../modelo/model.onnx; echo \"rc \$?\"
echo '### capacidades sin tensorrt'; python3 capacidades.py --salida /tmp/cap.txt | head -8
echo '### capacidades falsa'; python3 /prueba/jetson_falsa.py . capacidades.py --salida /tmp/cap2.txt | sed -n 3,8p
echo '### motor falso'; python3 /prueba/jetson_falsa.py . motor.py ../motores/resnet50-fp32.engine
echo '### motor de otra version'; python3 /prueba/jetson_falsa.py . motor.py ../motores/resnet50-int8.engine; echo \"rc \$?\"
echo '### inferir'; python3 /prueba/jetson_falsa.py . inferir.py fp16 ../fotos/$FOTO
echo '### evaluar'; python3 /prueba/jetson_falsa.py . evaluar.py fp32 --limite 120 --salida /root/dojo/tensorrt/capturas/evaluar-prueba.txt
echo '### construir sin trtexec'; TRTEXEC=/no/existe bash construir.sh fp16 | tail -3; echo \"rc \${PIPESTATUS[0]}\"
mkdir -p /tmp/g && cp ./*.py ./*.sh /tmp/g/
sed 's/^OPSET_MAX=.*/OPSET_MAX=12/' caso.env > /tmp/g/caso.env
echo '### construir opset'; DOJO=/root/dojo TRTEXEC=/bin/true bash /tmp/g/construir.sh fp32 | tail -3; echo \"rc \${PIPESTATUS[0]}\"
sed 's/^RESERVA_CONSTRUIR_MIB=.*/RESERVA_CONSTRUIR_MIB=99999999/' caso.env > /tmp/g/caso.env
echo '### construir memoria'; DOJO=/root/dojo TRTEXEC=/bin/true bash /tmp/g/construir.sh fp32 | tail -4; echo \"rc \${PIPESTATUS[0]}\"
echo '### construir con trtexec de mentira'; DOJO=/root/dojo TRTEXEC=/bin/true bash construir.sh fp32 | tail -2; echo \"rc \${PIPESTATUS[0]}\"; grep -A1 '### codigo' capturas/construir-fp32.txt
"
