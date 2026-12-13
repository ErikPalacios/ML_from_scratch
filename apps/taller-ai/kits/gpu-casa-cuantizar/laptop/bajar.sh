#!/usr/bin/env bash
# Baja los GGUF de la estación 5 a modelos/ y revisa su tamaño y su sha256. Corre en la laptop (Ubuntu de WSL) y en tu Mac.
#   bash laptop/bajar.sh q4       # Qwen3-4B-Q4_K_M.gguf (≈ 2.5 GB): el 4B en 4 bits para llama.cpp (y el ensayo de tu Mac)
#   bash laptop/bajar.sh llama2   # Llama 2 7B Q4_0 (≈ 3.8 GB): el modelo de la tabla pública de llama-bench
# Los pesos de vLLM (safetensors) no pasan por aquí: los baja vLLM al arrancar, de un commit fijo (--revision).
# Si un archivo ya está y su sha256 coincide, no lo vuelve a bajar. Pide curl y python3 (vienen en Ubuntu y en la Mac).
set -euo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
case "${1:-}" in
  q4)     PRE=GGUF_Q4 ;;
  llama2) PRE=GGUF_LLAMA2 ;;
  *) echo "uso: bash $0 q4 | llama2"; exit 2 ;;
esac
ARCHIVO="$(leer "$PRE")"; URL="$(leer "${PRE}_URL")"; SHA="$(leer "${PRE}_SHA256")"; BYTES="$(leer "${PRE}_BYTES")"
DESTINO="$KIT/modelos/$ARCHIVO"
mkdir -p "$KIT/modelos"
huella() { python3 -c 'import hashlib,sys
h=hashlib.sha256()
with open(sys.argv[1],"rb") as f:
    for b in iter(lambda: f.read(1<<24), b""): h.update(b)
print(h.hexdigest())' "$1"; }

if [ -f "$DESTINO" ] && [ "$(huella "$DESTINO")" = "$SHA" ]; then
  echo "ya está: modelos/$ARCHIVO ($BYTES bytes, sha256 $SHA)"; exit 0
fi
echo "== bajando $ARCHIVO ($(( BYTES / 1000000 )) MB) de $URL"
curl -fL --retry 3 -C - -o "$DESTINO.bajando" "$URL"
TAM="$(wc -c < "$DESTINO.bajando" | tr -d ' ')"
[ "$TAM" = "$BYTES" ] || { echo "✗ pesa $TAM bytes y debería pesar $BYTES: vuelve a correr (sigue donde se quedó)"; exit 1; }
H="$(huella "$DESTINO.bajando")"
[ "$H" = "$SHA" ] || { rm -f "$DESTINO.bajando"; echo "✗ sha256 $H, y el de caso.env es $SHA: no es el archivo fijado (se borró)"; exit 1; }
mv "$DESTINO.bajando" "$DESTINO"
echo "✓ modelos/$ARCHIVO · $TAM bytes · sha256 $H"
