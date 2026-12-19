#!/usr/bin/env bash
# Arranca llama-server con lo que dice servidor.env. Lo lanza «python3 mundo/servidor.py arrancar [4b|1.7b|0.6b]».
# Viene dado (la estación 1 de IA Privada es la que lo enseña); en esta estación importan dos opciones:
#   --jinja           usa la plantilla de chat que trae el GGUF: es la que escribe las tools en el prompt y la que
#                     convierte las <tool_call> que escribe el modelo en «tool_calls» de la respuesta (en 1.2.0 ya
#                     viene prendido; se escribe para que se vea). Sin ella, una petición con tools da HTTP 500
#   --reasoning off   sin el bloque de «pensamiento» de Qwen3 antes de cada respuesta
# Y en esta estación una tercera: con ENTRADA_ESPECIAL=off, --no-chat-input-special (los tokens de la plantilla escritos
# dentro de un mensaje se leen como texto, no como tokens de control)
set -euo pipefail
cd "$(dirname "$0")"
ELEGIDO="${DOJO_MODELO_ARCHIVO:-}"
source servidor.env
MODELO="${ELEGIDO:-$MODELO}"
ENTRADA_ESPECIAL="${DOJO_ENTRADA_ESPECIAL:-${ENTRADA_ESPECIAL:-on}}"
EXTRA=()
if [ "$ENTRADA_ESPECIAL" = "off" ]; then EXTRA+=(--no-chat-input-special); fi
exec llama-server \
  -m "$MODELO" \
  --alias "$ALIAS" \
  --host "$HOST" --port "$PUERTO" \
  -c "$CONTEXTO" -np "$PARALELO" \
  --jinja \
  --reasoning "$RAZONAMIENTO" \
  --api-key "$CLAVE" \
  ${EXTRA[@]+"${EXTRA[@]}"}
