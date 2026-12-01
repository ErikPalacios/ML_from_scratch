#!/bin/sh
# Lo que corre el contenedor del RAG al arrancar. El índice se arma aquí, en el servidor, la primera vez (y cuando
# cambia la versión del RAG): con los documentos del despacho y el e5 del paquete, sin salir a ninguna parte.
set -e
cd /app
MARCA="indices/.version-rag"
if [ "$(cat "$MARCA" 2>/dev/null)" != "$VERSION_RAG" ]; then
  python mundo/crear.py
  echo "$VERSION_RAG" > "$MARCA"
fi
exec uvicorn api:app --app-dir pipeline --host 0.0.0.0 --port 9932 --no-access-log
