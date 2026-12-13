# La imagen de la banda (estación 5 de «IA en el borde»). Se construye en tu Mac con mac/construir.sh:
#   docker buildx build --platform linux/arm64 --provenance=false --sbom=false --load -t dojo/banda:<huella> -f Dockerfile <contexto>
# El contexto lo arma mac/contexto.sh en ~/dojo-b5/contexto/ (este archivo, arranque.py, camara/, modelo/, caso.env,
# contrato.json y HUELLA). No se toca salvo que un arreglo lo pida.
#
# Lo que va dentro: el código (las copias byte por byte de las estaciones 2, 3 y 4), el contrato del modelo (el ONNX, que sirve en
# cualquier Jetson) y lo que el código pide del sistema (numpy, Pillow). Lo que NO va dentro: CUDA, cuDNN, TensorRT ni las
# bibliotecas de Tegra (en JetPack 4 las monta el runtime de NVIDIA desde la Jetson al arrancar: --runtime nvidia) y el engine
# (solo sirve en la versión de TensorRT y el tipo de GPU donde se construyó: nace en el primer arranque, en el volumen /motores).

# La base, fijada por su digest: el tag (r32.7.1) es para leer; el digest manda. Si NVIDIA cambiara lo que hay detrás del tag,
# o lo borrara, esta línea no cambia de significado (y la copia propia de mac/respaldar-base.sh la restaura).
ARG BASE=nvcr.io/nvidia/l4t-base:r32.7.1@sha256:a374d81695f172fcda9da8db23f60d8bc35948762f71f3ee69564b4f6be5ef1c
FROM ${BASE}

ENV LANG=C.UTF-8 PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1

# Capa 1 · lo del sistema, lo que menos cambia. numpy 1.13.3 de apt (el de Ubuntu 18.04, el mismo de JetPack: el 1.19.5 de pip da
# «Illegal instruction» en la Nano, estación 2) y pip; sin las recomendaciones y sin las listas de apt (no sirven en la imagen).
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3-numpy python3-pip \
 && rm -rf /var/lib/apt/lists/*

# Capa 2 · pip 21.3.1 (el último para Python 3.6) y Pillow 8.4.0 (el último con ruedas para 3.6): las versiones de la estación 2.
RUN python3 -m pip install --no-cache-dir pip==21.3.1 \
 && python3 -m pip install --no-cache-dir Pillow==8.4.0

# Capa 3 · el contrato del modelo (≈ 94 MB): cambia cuando cambia el modelo de fábrica (la estación 7 trae los nuevos al volumen).
COPY modelo/ /opt/dojo/modelo/

# Capa 4 · el código de la estación 3 (y sus copias de la 2 y la 4): lo que más cambia, al final, para que una actualización
# de solo código mande kilobytes y no todo lo de arriba.
COPY camara/ /opt/dojo/camara/
COPY caso.env contrato.json HUELLA arranque.py /opt/dojo/

# El engine vive aquí, fuera de la imagen: un volumen (docker run -v dojo-motores:/motores) que sobrevive a cambiar de imagen.
VOLUME /motores
WORKDIR /opt/dojo
# docker stop manda esta señal: camara.py la recibe como Ctrl+C, suelta la cámara y escribe su captura.
STOPSIGNAL SIGINT
# Sano = el engine ya cargó (arranque.py dejó /tmp/banda.lista) y camara.py sigue vivo. Construir el engine tarda minutos:
# --start-period le da 15 min antes de contar fallas.
HEALTHCHECK --interval=30s --timeout=5s --start-period=15m --retries=3 \
  CMD test -f /tmp/banda.lista && pgrep -f camara.py > /dev/null || exit 1
ENTRYPOINT ["python3", "/opt/dojo/arranque.py"]

# Las etiquetas al final (no cambian ninguna capa): de dónde salió la imagen, su base y su modelo.
ARG HUELLA=sin-huella
ARG ONNX_SHA256=desconocido
ARG BASE_DIGEST=sha256:a374d81695f172fcda9da8db23f60d8bc35948762f71f3ee69564b4f6be5ef1c
LABEL org.opencontainers.image.title="dojo/banda" \
      org.opencontainers.image.description="La banda de empaque (IA en el borde): la pipeline de la estación 3 para la Jetson Nano, JetPack 4.6.1" \
      org.opencontainers.image.source="https://dojo.trueml.app/borde/contenedor/" \
      org.opencontainers.image.version="${HUELLA}" \
      org.opencontainers.image.base.name="nvcr.io/nvidia/l4t-base:r32.7.1" \
      org.opencontainers.image.base.digest="${BASE_DIGEST}" \
      dojo.onnx.sha256="${ONNX_SHA256}" \
      dojo.huella="${HUELLA}"
