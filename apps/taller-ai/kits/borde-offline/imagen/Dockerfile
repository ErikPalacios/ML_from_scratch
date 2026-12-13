# La imagen de la estación 6 de «IA en el borde» (Sin internet): la de la estación 5 y, encima, una capa chica con el buffer, la
# banda que deja eventos y el enviador. Se construye en tu Mac con mac/construir.sh:
#   docker buildx build --platform linux/arm64 --provenance=false --sbom=false --load \
#     --build-arg BASE_B5=dojo/banda:<huella de la estación 5> -t dojo/banda-offline:<huella> -f Dockerfile <contexto>
# El contexto lo arma mac/contexto.sh en ~/dojo-b6/contexto/ (este archivo y offline/, con caso.env dentro). No se toca salvo que un arreglo
# lo pida.
#
# Por qué encima de la estación 5 y no desde cero: todo lo de abajo (l4t-base, numpy, Pillow, el modelo de 94 MB, la cámara y
# arranque.py) ya está en la Jetson. Esta imagen solo agrega una capa de kilobytes: llevarla manda eso, no 0.85 GB.
ARG BASE_B5=dojo/banda:sin-huella
FROM ${BASE_B5}

# La única capa nueva: el código de la estación 6 (Python 3.6, solo la biblioteca estándar), sus números (caso.env) y la
# captura sintética. Un solo COPY = una sola capa (cada COPY o RUN es una capa más que viaja).
COPY offline/ /opt/dojo/offline/

# El buffer vive aquí, fuera de la imagen: un volumen (docker run -v dojo-datos:/datos) que sobrevive a reiniciar, a cambiar de
# imagen y a un corte de luz. Lo comparten los dos contenedores: la banda escribe y el enviador lee y confirma.
VOLUME /datos
# Sano = el proceso de este contenedor (banda.py o enviador.py) existe y latió hace menos de 90 s (en /dev/shm: memoria, no
# microSD). El primer arranque de la banda construye el engine (minutos): --start-period le da 15 min antes de contar fallas.
# (Reemplaza el HEALTHCHECK de la estación 5, que buscaba camara.py.)
HEALTHCHECK --interval=30s --timeout=5s --start-period=15m --retries=3 \
  CMD python3 /opt/dojo/offline/servicio.py sano > /dev/null || exit 1
# docker stop manda SIGINT (lo hereda de la estación 5): banda.py termina el producto y cierra la base; enviador.py, su vuelta.
ENTRYPOINT ["python3", "/opt/dojo/offline/servicio.py"]
CMD ["banda"]

ARG HUELLA=sin-huella
LABEL org.opencontainers.image.title="dojo/banda-offline" \
      org.opencontainers.image.description="La banda de empaque sin internet (IA en el borde, estación 6): eventos a un buffer SQLite y un enviador a la Mac" \
      org.opencontainers.image.source="https://dojo.trueml.app/borde/offline/" \
      org.opencontainers.image.version="${HUELLA}" \
      org.opencontainers.image.base.name="${BASE_B5}" \
      dojo.huella="${HUELLA}"
