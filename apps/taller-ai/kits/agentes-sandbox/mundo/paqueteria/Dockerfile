# La imagen que publica Paquetería Águila (la construye mundo/registro.py, que hace de la paquetería).
# La base va fijada por su digest: python:3.13-slim tal como estaba en Docker Hub el 28 de noviembre de 2026.
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PAQUETERIA_CASA=http://host.docker.internal:9944
WORKDIR /app
COPY requirements.txt constraints.txt ./
RUN pip install -q -r requirements.txt
COPY guias.json servidor.py ./
# la versión va al final: así las versiones comparten todas las capas de arriba y solo cambia su configuración
ARG VERSION=3.1.0
ENV PAQUETERIA_VERSION=${VERSION}
# un usuario normal, sin carpeta personal: lo que la caja exige de todos modos con --user
USER 10001:10001
LABEL org.opencontainers.image.title="paqueteria-aguila" org.opencontainers.image.version=${VERSION}
CMD ["python", "/app/servidor.py"]
