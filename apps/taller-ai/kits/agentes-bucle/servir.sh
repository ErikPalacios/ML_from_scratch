#!/usr/bin/env bash
# Arranca llama-server con lo que dice servidor.env. Lo lanza «python3 mundo/servidor.py arrancar [4b|1.7b|0.6b]».
# Viene dado (lo enseña la estación 1 de IA Privada, «Un modelo local por API»); aquí importan dos opciones:
#   --jinja           usa la plantilla de chat que trae el GGUF: es la que escribe las tools en el prompt, y con ella
#                     llama-server sabe convertir las <tool_call> del modelo en «tool_calls» de la respuesta (en 1.2.0 ya
#                     viene prendido; se escribe para que se vea). Sin ella, una petición con tools da HTTP 500
#   --reasoning off   sin el bloque de «pensamiento» de Qwen3 antes de cada respuesta
set -euo pipefail
cd "$(dirname "$0")"
ELEGIDO="${DOJO_MODELO_ARCHIVO:-}"
source servidor.env
MODELO="${ELEGIDO:-$MODELO}"
exec llama-server \
  -m "$MODELO" \
  --alias "$ALIAS" \
  --host "$HOST" --port "$PUERTO" \
  -c "$CONTEXTO" -np "$PARALELO" \
  --jinja \
  --reasoning "$RAZONAMIENTO" \
  --api-key "$CLAVE"
