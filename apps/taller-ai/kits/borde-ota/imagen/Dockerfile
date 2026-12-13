# La imagen de la estación 7 de «IA en el borde» (Actualizar en campo): la de la estación 6 y, encima, una capa chica con el
# orquestador de las dos ranuras del modelo, la sombra y el supervisor. Se construye en tu Mac con mac/construir.sh:
#   docker buildx build --platform linux/arm64 --provenance=false --sbom=false --load \
#     --build-arg BASE_B6=dojo/banda-offline:<huella de la estación 6> -t dojo/banda-ota:<huella> -f Dockerfile <contexto>
# El contexto lo arma mac/contexto.sh en ~/dojo-b7/contexto/ (este archivo y ota/, con caso.env y TU criterio.py dentro). No se
# toca salvo que un arreglo lo pida.
#
# Por qué encima de la estación 6: todo lo de abajo (l4t-base, numpy, Pillow, el modelo de 94 MB, la cámara, arranque.py, el
# buffer y el enviador) ya está en la Jetson. Esta capa pesa kilobytes. Y el MODELO no viaja en la imagen: viaja en un paquete
# (pipeline/paquete.py) a una de las dos ranuras del volumen dojo-modelos. Cambiar de modelo no es cambiar de imagen.
ARG BASE_B6=dojo/banda-offline:sin-huella
FROM ${BASE_B6}

# La única capa nueva: el código de la estación 7 (Python 3.6, la biblioteca estándar), sus números (caso.env) y tu criterio.
COPY ota/ /opt/dojo/ota/

# Las dos ranuras del modelo y su estado (estado.json: el puntero) viven aquí, fuera de la imagen: un volumen (docker run
# -v dojo-modelos:/modelos) que sobrevive a reiniciar, a cambiar de imagen y a un corte de luz.
VOLUME /modelos
# Sano = la banda (banda.py o sombra.py) corre, latió hace menos de 90 s y su engine es el de su ranura (tamaño y fecha). Solo
# pone una etiqueta (healthy/unhealthy): Docker NO reinicia por esto. El que reinicia es el supervisor (ARRANQUE_MAX_S).
# (Reemplaza el HEALTHCHECK de la estación 6, que no conoce sombra.py ni las ranuras.)
HEALTHCHECK --interval=30s --timeout=10s --start-period=15m --retries=3 \
  CMD python3 /opt/dojo/ota/servicio_ota.py sano > /dev/null || exit 1
# docker stop manda SIGINT (lo hereda de la estación 5): el supervisor se lo pasa a la banda y sale antes de los 10 s.
ENTRYPOINT ["python3", "/opt/dojo/ota/servicio_ota.py"]
CMD ["banda"]

ARG HUELLA=sin-huella
LABEL org.opencontainers.image.title="dojo/banda-ota" \
      org.opencontainers.image.description="La banda de empaque con dos ranuras de modelo, sombra y vuelta atrás (IA en el borde, estación 7)" \
      org.opencontainers.image.source="https://dojo.trueml.app/borde/ota/" \
      org.opencontainers.image.version="${HUELLA}" \
      org.opencontainers.image.base.name="${BASE_B6}" \
      dojo.huella="${HUELLA}"
