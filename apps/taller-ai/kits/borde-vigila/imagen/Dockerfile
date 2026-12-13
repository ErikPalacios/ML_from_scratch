# La imagen de la estación 8 de «IA en el borde» (Vigilar lo que no ves): la de la estación 7 y, encima, una capa chica con el
# vigía (las métricas del equipo), el gancho que mide lo que ve el modelo y el enviador que también manda métricas. Se construye
# en tu Mac con mac/construir.sh:
#   docker buildx build --platform linux/arm64 --provenance=false --sbom=false --load \
#     --build-arg BASE_B7=dojo/banda-ota:<huella de la estación 7> -t dojo/banda-vigila:<huella> -f Dockerfile <contexto>
# El contexto lo arma mac/contexto.sh en ~/dojo-b8/contexto/ (este archivo y vigila/, con caso.env dentro). No se toca salvo
# que un arreglo lo pida.
#
# Por qué encima de la estación 7: todo lo de abajo (l4t-base, numpy, Pillow, el modelo, la cámara, arranque.py, el buffer, el
# enviador, las ranuras y el supervisor) ya está en la Jetson. Esta capa pesa kilobytes: la Jetson baja solo esa.
ARG BASE_B7=dojo/banda-ota:sin-huella
FROM ${BASE_B7}

# La única capa nueva: el código de la estación 8 (Python 3.6, la biblioteca estándar y el numpy de la imagen) y sus números.
COPY vigila/ /opt/dojo/vigila/

# Sano = lo de la estación 7 (la banda corre, late y su engine es el de su ranura) Y el vigía latió hace menos de 3 × MUESTRA_S;
# en el contenedor del enviador, que enviador_vigila.py lata. Solo pone una etiqueta: Docker NO reinicia por esto.
HEALTHCHECK --interval=30s --timeout=10s --start-period=15m --retries=3 \
  CMD python3 /opt/dojo/vigila/servicio_vigila.py sano > /dev/null || exit 1
# docker stop manda SIGINT (lo hereda de la estación 5): el supervisor se lo pasa a la banda; el vigía muere con su padre.
ENTRYPOINT ["python3", "/opt/dojo/vigila/servicio_vigila.py"]
CMD ["banda"]

ARG HUELLA=sin-huella
LABEL org.opencontainers.image.title="dojo/banda-vigila" \
      org.opencontainers.image.description="La banda de empaque vigilada: métricas del equipo y drift de la entrada por el buffer (IA en el borde, estación 8)" \
      org.opencontainers.image.source="https://dojo.trueml.app/borde/vigila/" \
      org.opencontainers.image.version="${HUELLA}" \
      org.opencontainers.image.base.name="${BASE_B7}" \
      dojo.huella="${HUELLA}"
