# Paso 1: la imagen de la API del RAG. La escribes tú.
#
# Contrato (lo revisa python verificar.py imagen):
# - FROM la base de Python por digest: python:3.13-slim@sha256:… (python mundo/imagenes.py te la da). Nunca una
#   etiqueta sola.
# - Primero requirements.txt y pip install --no-cache-dir; después el código: pipeline/, config.yaml,
#   mundo/comun.py y mundo/modelos.json. Así un cambio de código no reinstala las bibliotecas.
# - Un usuario sin privilegios con UID numérico (10001) y USER 10001. Las carpetas /app/indices y /app/cache se
#   crean aquí y son suyas: un volumen nuevo copia el dueño de la carpeta de la imagen.
# - Adentro no va nada de modelo/, almacen/, indices/, corridas/, .venv/ ni las llaves de llm.env y rag.env
#   (eso lo decide .dockerignore).
# - HEALTHCHECK contra GET /listo (no contra /health: ese solo dice que el proceso vive).
# - CMD en forma exec (con corchetes): uvicorn api:app --app-dir pipeline --host 0.0.0.0 --port 9932.
#
# Se construye con docker compose build api (o docker build -t dojo-rag/api:1 .)
