#!/usr/bin/env bash
# El código de la imagen (imagen/vigila/*.py) con el Python de la Jetson (3.6.9 + numpy 1.13.3): en dojo-camara-py36:jp46 (Ubuntu
# 18.04 como la Jetson, sin GPU) y la sintaxis en python:3.6-slim. ≈ 1 min. Deja entrada/mac-py36.txt (REAL de la Mac).
#   bash mac/probar-py36.sh
# Qué prueba (mac/pruebas_py36.py): que cada módulo se importa en 3.6, las medidas (gris, brillo, nitidez, bins) y cuánto
# tarda medir un cuadro, el gancho, una vuelta del vigía con /sys falso (registro válido, cuentas, boot_id, modo deducido de
# /sys), cuántos bytes escribe un registro en la microSD (/proc/self/io), el tope propio de la tabla metricas y el disco lleno
# (un tmpfs de 32 MB: las métricas se adelgazan y luego se sacrifican; ningún evento sin mandar se pierde por ellas).
set -uo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
SAL="${1:-$KIT/entrada/mac-py36.txt}"
IMG="${DOJO_IMAGEN_PY36:-dojo-camara-py36:jp46}"
PYM=python:3.6-slim
for i in "$IMG" "$PYM"; do
  docker image inspect "$i" > /dev/null 2>&1 || { echo "✗ falta la imagen «$i» (la de la estación 3: mac/probar-py36.sh de la cámara; docker pull $PYM)"; exit 1; }
done
VOL=dojo-prueba-b8-py36
trap 'docker volume rm $VOL > /dev/null 2>&1' EXIT
{
echo "# mac-py36 | probar-py36.sh v1 | $(date +%Y-%m-%dT%H:%M:%S%z) | host $(hostname -s)"
echo "# en contenedores de tu Mac: $IMG (Python 3.6.9 + numpy 1.13.3, sin GPU) y $PYM; no es la Jetson"
echo
echo "### sintaxis"
docker run --rm -v "$KIT:/kit:ro" $PYM python3 -c '
import ast, os
for d in ("/kit/imagen/vigila", "/kit/mac"):
    for n in sorted(os.listdir(d)):
        if n.endswith(".py") and (d.endswith("vigila") or n in ("raiz_falsa.py", "pruebas_py36.py", "receptor_vigila.py", "buzon.py", "reproducir.py")):
            ast.parse(open(os.path.join(d, n), encoding="utf-8").read(), filename=n); print("3.6", n)' 2>&1; echo "codigo $?"
docker run --rm -v "$KIT:/kit:ro" -v $VOL:/datos --tmpfs /chico:size=32m --entrypoint python3 "$IMG" /kit/mac/pruebas_py36.py 2>&1
echo "### fin"
} > "$SAL.tmp" 2>&1
mv "$SAL.tmp" "$SAL"
grep -E "^(✗|### resultado|ok [0-9]|mal|ms_por_medida|bytes_por_registro|escritos)" "$SAL" | tail -12
echo "→ $SAL"
grep -q "^ok \([0-9]*\)/\1$" "$SAL"
