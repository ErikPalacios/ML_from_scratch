# La imagen de tu RAG (el de la estación 5): el código y sus bibliotecas. Los modelos NO van aquí: llegan en el
# paquete, con su sha256 en el manifiesto firmado, y se montan de solo lectura en /app/modelo. Así una imagen sirve
# para cualquier versión de los modelos y el instalador revisa cada byte de los pesos.
# La base va por digest: lo que se construye hoy se construye igual en seis meses.
FROM python:3.13-slim@sha256:e48f59cdba69a3cbd9ed2cf0f348d90d45a8d350d98134cf1070bc106ee9ed90
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HF_HUB_OFFLINE=1 \
    VERSION_RAG=c11-e5-2026-11-22
WORKDIR /app
COPY requirements.txt /tmp/requirements.txt
# Se instala en la fábrica, que tiene internet. En el servidor nunca corre pip.
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt
COPY app/ /app/
COPY arrancar.sh /usr/local/bin/arrancar
RUN useradd --uid 10001 --no-create-home rag && mkdir -p /app/almacen /app/indices /app/cache /app/.taller \
    && chown -R rag /app/almacen /app/indices /app/cache /app/.taller && chmod +x /usr/local/bin/arrancar
USER rag
EXPOSE 9932
HEALTHCHECK --interval=10s --timeout=3s --start-period=120s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9932/health', timeout=2)"
CMD ["arrancar"]
