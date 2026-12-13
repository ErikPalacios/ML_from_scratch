#!/usr/bin/env bash
# Las pruebas con Docker en la Mac: la imagen de la estación (Python 3.6.9 + SQLite 3.22.0, como la Jetson) con la fuente
# sintética, y el receptor en python:3.6-slim. Corre kits/borde-offline/mac/probar-py36.sh (los MISMOS scripts de jetson/, con
# variables DOJO_*) y deja sus capturas REALES en reales/ (con construir.txt), de donde hacer_muestras.py las lleva al kit.
# Uso: bash probar-jetson.sh [<log>]      (≈ 10 min; Docker Desktop prendido, la imagen ya construida: mac/construir.sh)
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../borde-offline"
LOG="${1:-$SOL/reales/probar-py36.log}"
mkdir -p "$SOL/reales"
bash "$KIT/mac/probar-py36.sh" --salida "$SOL/reales" 2>&1 | tee "$LOG"
cp "$KIT/entrada/construir.txt" "$SOL/reales/construir.txt"
# Sin rutas de esta Mac en lo que se guarda en el repo: la carpeta de prueba → ~/dojo-b6, el repo → <repo>, la casa → ~.
python3 - "$SOL/reales" "$(cd "$SOL/../../../.." && pwd)" "${DOJO_B6:-$HOME/dojo-b6}" <<'PY'
import re, sys
from pathlib import Path
carpeta, repo, b6 = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
for f in carpeta.iterdir():
    if f.suffix not in (".txt", ".json", ".log"):
        continue
    t = f.read_text(errors="replace").replace(b6, "~/dojo-b6").replace(repo, "<repo>")
    t = re.sub(r"/private/tmp/claude-\d+/[\w./-]+", "~/dojo-b6/tmp", t).replace(str(Path.home()), "~")
    f.write_text(t)
PY
echo "→ $SOL/reales: $(cd "$SOL/reales" && ls | tr '\n' ' ')"
