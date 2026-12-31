FROM python:3.12-alpine
ARG MODELO=v3
ARG SERVICIO=clasificador
ENV MODELO=$MODELO SERVICIO=$SERVICIO PYTHONUNBUFFERED=1
WORKDIR /app
RUN mkdir /modelos && head -c 4096 /dev/zero > /modelos/v3.pt && head -c 6144 /dev/zero > /modelos/v4.pt
COPY app.py .
CMD ["python", "app.py"]
