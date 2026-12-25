#!/bin/bash
# Apaga la planta y borra su contenedor con todo lo de adentro:  bash limpia.sh
# Para recuperar también el espacio de la imagen (casi 1 GB):     bash limpia.sh --imagen
set -euo pipefail
docker rm --force --volumes dojo-planta 2>/dev/null || echo "no había planta prendida"
if [ "${1:-}" = --imagen ]; then
    docker image rm dojo-planta:1 || true
    echo "Las capas de la construcción se quedan en la caché de Docker, compartida con tus otros proyectos."
    echo "Si quieres soltarlas: docker builder prune   (lee la lista antes de decir que sí)"
fi
docker system df
