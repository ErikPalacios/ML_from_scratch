#!/usr/bin/env bash
# Arranca llama-server con lo que dice servidor.env. Lo lanza «python mundo/servidor.py arrancar <4b|1.7b|0.6b>».
#   --jinja     usa la plantilla de chat que trae el GGUF: es la que sabe escribir las tools en el prompt y leer
#               las <tool_call> de la respuesta para devolverlas como «tool_calls» (en 1.1.0 ya viene prendido;
#               se escribe para que se vea)
#   --reasoning off   sin el bloque de «pensamiento» de Qwen3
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
