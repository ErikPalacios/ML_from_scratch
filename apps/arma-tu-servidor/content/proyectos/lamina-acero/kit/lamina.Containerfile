# podman build -f lamina.Containerfile -t localhost/lamina:v7 .  (la etiqueta es la versión de la receta: nunca «latest»)
FROM docker.io/library/python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir numpy==2.5.5 pyyaml==6.0.5 asyncua==3.0.1 harvesters==1.4.3
COPY *.py config.yaml ./
# antes de guardar la imagen corre las pruebas: una versión que no pasa no existe
RUN python prueba.py && python servicio.py --prueba
# la cámara (simulada o real) la dice config.yaml. Cuando agregues la red compacta, aquí van torch y sus pesos
CMD ["python", "servicio.py", "--salida", "/datos"]
