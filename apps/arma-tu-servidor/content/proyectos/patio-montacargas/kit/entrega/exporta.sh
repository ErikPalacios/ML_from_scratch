#!/usr/bin/env bash
# Del modelo entrenado al motor TensorRT. Se corre EN la computadora del patio: el motor solo sirve en el mismo tipo de
# GPU y con la misma versión de TensorRT con que se construyó. No lo corrimos: aquí no hay una Jetson.
set -euo pipefail
PESOS=${1:?uso: exporta.sh patio-pose-v7.pt}
V=$(basename "$PESOS" .pt)

# region exporta
# cuatro fotos por tanda, una por cámara; FP16 porque aquí perder precisión cuesta más que ganar un milisegundo
yolo export model="$PESOS" format=engine quantize=16 imgsz=416,640 batch=4 device=0

# el examen: las mismas fotos guardadas, con el modelo de PyTorch y con el motor. Si el motor saca menos, no pasa
yolo pose val model="$PESOS" data=patio-examen.yaml imgsz=640 | tee "examen-$V-pytorch.txt"
yolo pose val model="$V.engine" data=patio-examen.yaml imgsz=416,640 batch=4 rect=False | tee "examen-$V-motor.txt"

# cada versión en su carpeta, y «actual» es solo una flecha: volver atrás es mover la flecha
sudo install -D "$V.engine" "/opt/patio/modelos/$V/patio-pose.engine"
sha256sum "/opt/patio/modelos/$V/patio-pose.engine" | sudo tee "/opt/patio/modelos/$V/SHA256"
readlink /opt/patio/modelos/actual | sudo tee /opt/patio/modelos/anterior || true
sudo ln -sfn "/opt/patio/modelos/$V" /opt/patio/modelos/actual
sudo systemctl restart patio
# endregion
