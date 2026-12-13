#!/usr/bin/env bash
# El código de la imagen (imagen/ota/*.py y pipeline/criterio.py) con el Python de la Jetson (3.6.9): en la imagen de verdad
# (dojo/banda-ota, Ubuntu 18.04 como la Jetson, sin GPU) y en python:3.6-slim. ≈ 1 min. Deja entrada/mac-py36.txt (REAL).
#   bash mac/probar-py36.sh
# Qué prueba: que cada módulo se importa en 3.6 (una anotación list[str], un dataclass o un := revientan aquí, no en la Jetson),
# que no usa lo que 3.6 no tiene (capture_output, fromisoformat), mac/probar-ranuras.sh completo DENTRO de la imagen, y
# criterio.py con una sombra y una vigilancia de números conocidos.
set -uo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
SAL="${1:-$KIT/entrada/mac-py36.txt}"
IMG="${DOJO_IMAGEN:-$(cat "${DOJO_B7:-$HOME/dojo-b7}/imagen.txt" 2>/dev/null)}"
PYM=python:3.6-slim
for i in "$IMG" "$PYM"; do
  [ -n "$i" ] && docker image inspect "$i" > /dev/null 2>&1 || { echo "✗ falta la imagen «$i» (bash mac/construir.sh; docker pull $PYM)"; exit 1; }
done
MODS="ranuras sombra falso servicio_ota criterio"
IMPORTAR="import sys; sys.path[:0] = ['/kit/imagen/ota', '/kit/pipeline']
for m in '$MODS'.split():
    __import__(m); print('importa', m)"
CRITERIO='
import sys, random; sys.path[:0] = ["/kit/pipeline"]
import json, criterio
c = json.load(open("/kit/entrada/criterio.json"))
r = random.Random(7)
filas = []
for n in range(1200):
    pc = r.uniform(0.6, 1.0); dc = r.random() < 0.08; dk = dc if r.random() < 0.9 else (r.random() < 0.06)
    filas.append({"n": str(n), "p_campeon": "%.3f" % (0.7 if dc else pc), "veredicto_campeon": "dudoso" if dc else "ok",
                  "p_candidato": "%.3f" % (0.7 if dk else pc), "veredicto_candidato": "dudoso" if dk else "ok",
                  "top1_campeon": "Apple", "top1_candidato": "Apple", "cuadros_sombra": "15", "caidas": "0", "fps": "18.6"})
ms = [{"ms_campeon": "%.1f" % r.gauss(28, 2), "ms_candidato": "%.1f" % r.gauss(29, 2)} for _ in range(3000)]
d = criterio.evaluar_sombra(filas, ms, c)
print("sombra", d["decision"], "·", "; ".join(d["razones"]))
print("sombra_corta", criterio.evaluar_sombra(filas[:300], ms, c)["decision"])
print("vigilancia_bien", criterio.evaluar_vigilancia({"productos": 400, "dudoso": 30, "fps": 18.6}, {"tasa_dudosos": 0.05, "fps": 18.6}, c)["decision"])
print("vigilancia_mal", criterio.evaluar_vigilancia({"productos": 400, "dudoso": 80, "fps": 18.6}, {"tasa_dudosos": 0.05, "fps": 18.6}, c)["decision"])
print("vigilancia_lenta", criterio.evaluar_vigilancia({"productos": 400, "dudoso": 20, "fps": 12.0}, {"tasa_dudosos": 0.05, "fps": 18.6}, c)["decision"])
'
{
echo "# mac-py36 | probar-py36.sh v1 | $(date +%Y-%m-%dT%H:%M:%S%z) | host $(hostname -s)"
echo "# en contenedores de tu Mac: la imagen de la estación 7 (sin GPU) y python:3.6-slim"
echo
echo "### lados"
echo "imagen $IMG $(docker run --rm --entrypoint python3 "$IMG" -c 'import sys, numpy; print("python", sys.version.split()[0], "numpy", numpy.__version__)')"
echo "slim $(docker run --rm $PYM python3 -c 'import sys; print("python", sys.version.split()[0])')"
echo "### importar_imagen"
docker run --rm -v "$KIT:/kit:ro" --entrypoint python3 "$IMG" -c "$IMPORTAR" 2>&1; echo "codigo $?"
echo "### importar_slim"
echo "(sin numpy ni TensorRT: solo lo que no los pide al importar)"
docker run --rm -v "$KIT:/kit:ro" $PYM python3 -c "${IMPORTAR/sombra falso servicio_ota /}" 2>&1; echo "codigo $?"
echo "### prohibido"
echo "(capture_output=, .fromisoformat(, import dataclasses: 3.6 no los tiene; := y list[str] ya revientan al importar)"
N="$(grep -nE 'capture_output *=|\.fromisoformat\(|^ *(from|import) dataclasses' "$KIT"/imagen/ota/*.py "$KIT/pipeline/criterio.py" | wc -l | tr -d ' ')"
echo "lineas $N"
echo "### criterio"
docker run --rm -v "$KIT:/kit:ro" --entrypoint python3 "$IMG" -c "$CRITERIO" 2>&1; echo "codigo $?"
echo "### ranuras_en_la_imagen"
docker run --rm -v "$KIT:/kit:ro" --entrypoint bash "$IMG" -c 'bash /kit/mac/probar-ranuras.sh /tmp/r.txt > /dev/null 2>&1; c=$?; grep -E "^(✓|✗|fallas|# ranuras)" /tmp/r.txt; echo "codigo $c"'
echo "### fin"
} > "$SAL.tmp" 2>&1
mv "$SAL.tmp" "$SAL"
cat "$SAL"
echo "→ $SAL"
! grep -q "^codigo [1-9]" "$SAL"
