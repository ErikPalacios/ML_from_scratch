#!/usr/bin/env bash
# Corre el Guiado de la estación 3 de «Tu GPU en casa» en una carpeta limpia, como lo haría una persona, con los archivos
# de esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar y, en entrada/, las MUESTRAS del laboratorio. Incluye los comandos de los precálculos («pc …»).
# Uso: VENV=/ruta/a/un/venv bash probar.sh <carpeta-vacía>    (≈ 40 s; el venv con torch 2.15.0 y torchvision 0.29.2)
# Lo que solo pasa en la laptop (medir.sh por SSH, el contenedor con la GPU) no se corre aquí: queda pendiente en la página,
# con «donde: propia» y sin salida. Nada de lo que sale de la laptop se inventa.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../gpu-casa-vram"
D="$1"; LOG="$D.log"
: "${VENV:?VENV=/ruta/al/venv con torch 2.15.0}"
export PATH="$VENV/bin:$PATH"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline --exclude ./modelo.json \
  --exclude ./prediccion.json --exclude ./prediccion.md --exclude ./comparacion.json --exclude ./comparacion.md --exclude ./.venv \
  -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" sh -c 'python --version; python -c "import torch, torchvision; print(\"torch\", torch.__version__, \"· torchvision\", torchvision.__version__, \"· CUDA en esta Mac:\", torch.cuda.is_available())"'
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python verificar.py mundo scripts entrada
paso "p0 esqueleto" python verificar.py estaticos contar prediccion comparar oom listo

# paso 1 · los bloques que no dependen del batch
usa pipeline/presupuesto.py
py "pc pesos" <<'EOF'
# Cuánto ocupa la ResNet-50 en FP32 antes de ver una sola foto: parámetros × 4 bytes, y cuánto suma cada bloque al entrenar.
P, MIB = 23_534_669, 2**20
for nombre, n in (("pesos", 1), ("+ gradientes", 1), ("+ AdamW (2 estados)", 2)):
    print(f"{nombre:<20} {n} × {P:,} × 4 B = {n * P * 4 / MIB:6.1f} MiB")
BUF = 212_904   # los buffers de BatchNorm (promedio y varianza de cada canal): no se entrenan, pero viajan con los pesos
print(f"entrenar con AdamW: 4 × 4 = 16 B por parámetro → {P * 16 / MIB:.1f} MiB, + buffers {BUF / MIB:.1f} = {(P * 16 + BUF) / MIB:.1f} MiB antes de las activaciones")
print(f"inferir: solo los pesos → {P * 4 / MIB:.1f} MiB, + buffers = {(P * 4 + BUF) / MIB:.1f} MiB (4× menos)")
EOF
py "p1 estaticos" <<'EOF'
# Los tres bloques estáticos, por modo y por optimizador (en MiB). Los parámetros y buffers son los de la ResNet-50 de 13 clases.
import sys; sys.path[:0] = ["pipeline", "."]
import presupuesto as pr
P, BUF = 23_534_669, 212_904
for modo in ("inferencia", "entrenamiento"):
    for opt in ("sgd", "sgd-momentum", "adamw"):
        e = pr.estaticos(P, BUF, modo, opt, 4)
        print(f"{modo:<13} {opt:<12} " + " · ".join(f"{k} {v / 2**20:6.1f}" for k, v in e.items())
              + f" · suma {sum(e.values()) / 2**20:6.1f}")
try:
    pr.estaticos(P, BUF, "entrenamiento", "adam8bit", 4)
except ValueError as x:
    print("ValueError:", x)
EOF
paso "p1 verificar" python verificar.py estaticos

# paso 2 · contar en la Mac: parámetros y activaciones
usa pipeline/contar.py
py "pc activaciones" <<'EOF'
# A mano, solo la primera capa: la conv1 de la ResNet-50 saca 64 canales de 112 × 112 por foto, y cada número son 4 bytes.
# BatchNorm y ReLU guardan cada una su propia copia de ese tamaño para el backward; maxpool baja a 56 × 56.
MIB = 2**20
conv1 = 64 * 112 * 112 * 4
print(f"salida de conv1: 64 × 112 × 112 × 4 B = {conv1:,} B = {conv1 / MIB:.2f} MiB por foto")
print(f"la guardan bn1 (su entrada) y relu (su salida): ≈ {2 * conv1 / MIB:.2f} MiB")
print(f"maxpool → 64 × 56 × 56 × 4 B = {64 * 56 * 56 * 4 / MIB:.2f} MiB")
print("y la red tiene 53 capas más: por eso se cuenta con PyTorch, no a mano")
EOF
paso "p2 contar" python pipeline/contar.py
paso "p2 modelo" sh -c 'python -c "import json; d = json.load(open(\"modelo.json\")); print(json.dumps({k: d[k] for k in (\"parametros\", \"buffers_bytes\", \"activaciones_por_imagen\", \"pico_inferencia_por_imagen\", \"pico_inferencia_capa\")}, indent=1))"'
paso "p2 verificar" python verificar.py contar

# paso 3 · la predicción
py "pc batch" <<'EOF'
# El batch máximo al entrenar, a mano: lo fijo (Windows + contexto + estáticos con su margen) y lo que suma cada foto.
import json, sys; sys.path[:0] = ["."]
from mundo.comun import caso
c, m = caso(), json.load(open("modelo.json"))
MIB, k = 2**20, 1 + c["MARGEN_PCT"] / 100
est = m["parametros"] * 16 + m["buffers_bytes"]
fijo = c["WINDOWS_MIB"] + c["CONTEXTO_MIB"] + est / MIB * k
foto = m["activaciones_por_imagen"] / MIB * k
for vram, gpu in ((6144, "RTX 2060 6 GB"), (4096, "RTX 2050 4 GB")):
    print(f"{gpu}: ({vram} − {fijo:.1f}) / {foto:.2f} = {(vram - fijo) / foto:.1f} → batch {int((vram - fijo) // foto)}")
EOF
paso "p3 presupuesto" python pipeline/presupuesto.py
paso "p3 victus" sh -c 'python pipeline/presupuesto.py --muestra victus15-rtx2050 | grep "^## "'
paso "p3 verificar" python verificar.py prediccion

# paso 4 · la medición: lo que corre en la laptop
paso "p4 bash" sh -c 'bash -n laptop/medir.sh && echo "laptop/medir.sh: sintaxis ok"; grep -n "^IMAGEN=\|docker run\|nvidia-smi" laptop/medir.sh'
paso "p4 ensayo" sh -c 'python laptop/medir.py --ensayo --caso caso.env 2>&1 | sed -n "1,40p"'
paso "p4 verificar" python verificar.py scripts

# paso 5 · comparar la predicción con lo medido
usa pipeline/comparar.py
paso "p5 secciones" grep -n "^### " entrada/medicion-cruda.txt
paso "p5 etapas" sh -c "sed -n '/^### windows\$/,/^### wsl/p' entrada/medicion-cruda.txt | sed '\$d'; sed -n '/^### etapas/,/^### inferencia/p' entrada/medicion-cruda.txt | sed '\$d'"
py "pc contexto" <<'EOF'
# El contexto de CUDA no lo ve PyTorch: es lo que nvidia-smi dice usado, menos lo de Windows, menos lo que PyTorch apartó.
usado, windows, reservado = 600.0, 312.0, 2.0
print(f"etapa «contexto» de la muestra: {usado:.0f} − {windows:.0f} − {reservado:.0f} = {usado - windows - reservado:.0f} MiB")
print("el supuesto de caso.env era 400 MiB: el recálculo usa el medido")
EOF
paso "p5 comparar" python pipeline/comparar.py
paso "p5 video" sh -c 'python pipeline/comparar.py --muestra laboratorio-con-video | grep "^- "'
paso "p5 victus" sh -c 'python pipeline/comparar.py --muestra victus15-rtx2050 | grep "^- "'
paso "p5 verificar" python verificar.py comparar

# paso 6 · el OOM a propósito
usa pipeline/oom.py
paso "p6 mensaje" sh -c "sed -n '/^### oom/,/^### windows-despues/p' entrada/medicion-cruda.txt | sed '\$d' | fold -w 120"
paso "p6 oom" python pipeline/oom.py
paso "p6 fragmentado" python pipeline/oom.py --muestra fragmentado
paso "p6 con-proceso" python pipeline/oom.py --muestra con-proceso
paso "p6 no-es-oom" python pipeline/oom.py --muestra no-es-oom
paso "p6 verificar" python verificar.py oom

# paso 7 · listo: todo de la misma entrada
paso "p7 huellas" sh -c 'shasum -a 256 entrada/medicion-cruda.txt modelo.json prediccion.json | cut -c1-16,65-; python -c "import json; print(json.dumps(json.load(open(\"comparacion.json\"))[\"huellas\"], indent=1))" | cut -c1-40'
paso "final verificar" python verificar.py
