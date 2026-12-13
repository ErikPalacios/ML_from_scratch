#!/usr/bin/env bash
# Lleva el campo etiquetado a la laptop, reentrena allá (laptop/reentrenar.sh, en su GPU) y trae el resultado a tu Mac.
# En tu Mac. ≈ 1 min de copias + lo que tarde el reentreno [estimación del kit].
#   bash mac/reentrenar-laptop.sh                 # a laptop-dojo (HOST_LAPTOP de caso.env)
# Lleva: laptop/reentrenar.{py,sh}, caso.env y ~/dojo-b7/campo/ (manifest-campo.csv y fotos/; nada más del campo).
# Trae: ~/dojo-b7/reentreno/ (el modelo nuevo, sus pesos y reentreno.json) y entrada/reentreno.txt (la captura).
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
HOST="${DOJO_LAPTOP:-$(leer HOST_LAPTOP)}"
B7="${DOJO_B7:-$HOME/dojo-b7}"; CAMPO="${DOJO_CAMPO:-$B7/campo}"
[ -f "$CAMPO/manifest-campo.csv" ] || { echo "✗ falta $CAMPO/manifest-campo.csv: python3 pipeline/lazo.py"; exit 1; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/ota/laptop" "$TMP/ota/campo"
cp "$KIT/laptop/reentrenar.py" "$KIT/laptop/reentrenar.sh" "$TMP/ota/laptop/"; cp "$KIT/caso.env" "$TMP/ota/"
cp "$CAMPO/manifest-campo.csv" "$TMP/ota/campo/"
python3 - "$CAMPO" "$TMP/ota/campo" <<'PY'
import csv, os, shutil, sys
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(os.path.join(dst, "fotos"), exist_ok=True)
for f in csv.DictReader(open(os.path.join(src, "manifest-campo.csv"), encoding="utf-8")):
    shutil.copy2(os.path.join(src, f["ruta"]), os.path.join(dst, f["ruta"]))
PY
echo "== a $HOST:~/dojo/ota/ ($(du -sh "$TMP/ota" | cut -f1), $(find "$TMP/ota/campo/fotos" -type f | wc -l | tr -d ' ') fotos)"
COPYFILE_DISABLE=1 tar -C "$TMP" -czf - ota | ssh "$HOST" 'rm -rf ~/dojo/ota/campo && mkdir -p ~/dojo && tar -xzf - -C ~/dojo'
ssh "$HOST" 'bash ~/dojo/ota/laptop/reentrenar.sh'
mkdir -p "$B7/reentreno" "$KIT/entrada/anteriores"
# Una ruta por archivo: el scp de hoy (OpenSSH ≥ 9.0) habla SFTP y no expande {a,b} del lado remoto («No such file»).
rutas=()
for f in model.onnx labels.json preprocesado.json paridad.json export.json pesos.pt reentreno.json reentreno.txt; do
  rutas+=("$HOST:dojo/ota/reentreno/$f")
done
scp -q "${rutas[@]}" "$B7/reentreno/"
[ -f "$KIT/entrada/reentreno.txt" ] && mv "$KIT/entrada/reentreno.txt" "$KIT/entrada/anteriores/reentreno-$(date +%Y%m%d-%H%M%S).txt"
cp "$B7/reentreno/reentreno.txt" "$KIT/entrada/reentreno.txt"
echo "✓ en $B7/reentreno/ y entrada/reentreno.txt · siguiente: ~/dojo-a4/.venv/bin/python pipeline/paquete.py --reentreno $B7/reentreno"
