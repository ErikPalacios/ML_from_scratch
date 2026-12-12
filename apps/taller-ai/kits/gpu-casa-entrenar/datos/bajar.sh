#!/usr/bin/env bash
# Baja el Grocery Store Dataset (licencia MIT) fijado en un commit, revisa su sha256 y lo deja en datos/, SIN la carpeta de
# iconic images (esas fotos las bajaron los autores de terceros: no son suyas, y nada dice que la licencia MIT las cubra).
# Corre igual en tu Mac (bash 3.2) y en Ubuntu de la laptop (WSL). Solo pide curl y python3 (para descomprimir sin unzip).
#   bash datos/bajar.sh                 # en la carpeta del kit (la Mac)
#   bash ~/dojo/entrenar/datos/bajar.sh # en la laptop, por SSH
# ≈ 124 MB de descarga; ≈ 130 MB en disco ya descomprimido. Si ya está y su marca coincide, no baja nada.
set -euo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:-$KIT/datos}"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
COMMIT="$(leer DATASET_COMMIT)"
SHA="$(leer DATASET_SHA256)"
[ -n "$COMMIT" ] && [ -n "$SHA" ] || { echo "no encuentro DATASET_COMMIT o DATASET_SHA256 en $KIT/caso.env"; exit 1; }
URL="https://github.com/marcusklasson/GroceryStoreDataset/archive/$COMMIT.zip"
CARPETA="$DEST/GroceryStoreDataset-$COMMIT"
MARCA="$CARPETA/.bajado-sha256"

sha256() { if command -v sha256sum >/dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }

mkdir -p "$DEST"
if [ -f "$MARCA" ] && [ "$(cat "$MARCA")" = "$SHA" ]; then
  echo "== ya estaba: $CARPETA (zip $SHA)"
else
  TMP="$(mktemp -d "$DEST/.bajando.XXXXXX")"
  trap 'rm -rf "$TMP"' EXIT
  echo "== bajando $URL (≈ 124 MB)"
  if [ -t 2 ]; then BARRA=--progress-bar; else BARRA=-sS; fi   # la barra solo en una terminal; en un log, nada
  curl -fL --retry 3 "$BARRA" -o "$TMP/gsd.zip" "$URL"
  REAL="$(sha256 "$TMP/gsd.zip")"
  if [ "$REAL" != "$SHA" ]; then
    echo "✗ el sha256 del zip es $REAL y caso.env espera $SHA: no es el dataset fijado (¿se cortó la descarga?). No se descomprime."
    exit 1
  fi
  echo "== sha256 ok: $REAL ($(wc -c < "$TMP/gsd.zip" | tr -d ' ') bytes)"
  python3 -m zipfile -e "$TMP/gsd.zip" "$TMP/x"
  rm -rf "$CARPETA"
  mv "$TMP/x/GroceryStoreDataset-$COMMIT" "$CARPETA"
  rm -rf "$CARPETA/dataset/iconic-images-and-descriptions" "$CARPETA/sample_images"
  echo "$SHA" > "$MARCA"
fi

echo "== sin iconic images: $([ -d "$CARPETA/dataset/iconic-images-and-descriptions" ] && echo "NO, todavía están" || echo sí)"
for parte in train val test; do
  echo "$parte: $(find "$CARPETA/dataset/$parte" -name '*.jpg' | wc -l | tr -d ' ') fotos (las 81 clases finas)"
done
echo "== en disco: $(du -sh "$CARPETA" | cut -f1) en $CARPETA"
