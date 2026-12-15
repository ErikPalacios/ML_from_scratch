# Paso 1: la imagen de la API del RAG. Lleva el código y sus bibliotecas, y nada más: ni los modelos (se montan de
# solo lectura), ni el índice (es un dato: lo arma el servicio indexar en su volumen), ni las llaves (llegan por
# env_file al arrancar). Así la misma imagen sirve con cualquier índice y en cualquier máquina.
# La base va por digest: lo que se construye hoy se construye igual en seis meses.
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
# Primero las bibliotecas (cambian poco) y después el código (cambia seguido): un cambio en pipeline/ reusa esta capa.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Un usuario sin privilegios, con UID fijo. Las carpetas donde se montan los volúmenes se crean aquí, ya suyas: un
# volumen nuevo copia el dueño de la carpeta de la imagen (si no, indexar no podría escribir el índice).
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin rag \
    && mkdir -p /app/indices /app/cache && chown 10001 /app/indices /app/cache
COPY mundo/comun.py mundo/modelos.json mundo/
COPY config.yaml .
COPY pipeline/ pipeline/
USER 10001
EXPOSE 9932
# Lista de verdad: /listo revisa el índice, los modelos, el LLM con su llave y las llaves de las personas.
HEALTHCHECK --interval=5s --timeout=4s --start-period=60s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9932/listo', timeout=3)"]
# Forma exec: uvicorn es el proceso 1 y recibe el SIGTERM de docker stop. 0.0.0.0: escucha en la red del contenedor.
CMD ["uvicorn", "api:app", "--app-dir", "pipeline", "--host", "0.0.0.0", "--port", "9932", "--no-access-log"]
