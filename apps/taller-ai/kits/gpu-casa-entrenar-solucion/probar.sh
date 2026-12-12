#!/usr/bin/env bash
# Corre el Guiado de la estación 4 de «Tu GPU en casa» en una carpeta limpia, como lo haría una persona, con los archivos
# de esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar y, en entrada/, las MUESTRAS del laboratorio. Incluye los comandos de los precálculos («pc …»).
# Uso: VENV=/ruta/a/un/venv bash probar.sh <carpeta-vacía>
#   VENV: un venv con requirements.txt del kit (torch 2.15.0, torchvision 0.29.2, onnx, onnxruntime, onnxscript).
#   GSD=/ruta/a/GroceryStoreDataset-<commit> (opcional): usa esas fotos ya bajadas en vez de correr datos/bajar.sh (124 MB).
#   TORCH_HOME (opcional): dónde están (o se bajan) los pesos de ImageNet (97.8 MB).
# ≈ 4 min en una Mac con M4 (la escalera y el ensayo corren en MPS). Lo que solo pasa en la laptop (entrenar.sh por SSH, el
# contenedor con la GPU) no se corre aquí: queda pendiente en la página, con «donde: propia» y sin salida.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../gpu-casa-entrenar"
D="$1"; LOG="$D.log"
: "${VENV:?VENV=/ruta/al/venv con requirements.txt del kit}"
export PATH="$VENV/bin:$PATH"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline --exclude ./corridas --exclude ./modelo \
  --exclude ./cache --exclude ./comparacion.json --exclude ./comparacion.md --exclude ./.venv --exclude './datos/GroceryStoreDataset-*' \
  --exclude ./datos/manifest.csv --exclude ./datos/labels.json --exclude ./datos/datos.json --exclude ./datos/datos.md -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" sh -c 'python --version; python -c "import torch, torchvision, onnx, onnxruntime; print(\"torch\", torch.__version__, \"· torchvision\", torchvision.__version__, \"· onnx\", onnx.__version__, \"· onnxruntime\", onnxruntime.__version__); print(\"MPS (la GPU de la Mac):\", torch.backends.mps.is_available(), \"· CUDA:\", torch.cuda.is_available())"'
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/muestras -prune -o -path ./mundo/grocery -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python verificar.py mundo scripts entrada
paso "p0 esqueleto" python verificar.py datos paso epoca escalera mac comparar exportar listo

# paso 1 · los datos: bajar las fotos y elegir las 13 clases
if [ -n "${GSD:-}" ]; then
  COMMIT="$(grep -m1 '^DATASET_COMMIT=' caso.env | cut -d= -f2 | cut -d' ' -f1)"
  mkdir -p datos && ln -s "$GSD" "datos/GroceryStoreDataset-$COMMIT"
  paso "p1 bajar" sh -c "echo '(probar.sh: las fotos de \$GSD, ya bajadas por bajar.sh)'; ls datos/GroceryStoreDataset-*/; cat datos/GroceryStoreDataset-*/.bajado-sha256"
else
  paso "p1 bajar" bash datos/bajar.sh
fi
paso "p1 indices" sh -c 'head -3 mundo/grocery/train.txt; echo; head -2 mundo/grocery/classes.csv | cut -c1-110; echo; wc -l mundo/grocery/*.txt'
usa pipeline/datos.py
py "p1 elegir" <<'EOF'
# Del dataset a las 13 clases: cuántas gruesas hay, qué id tiene cada una de las nuestras, y la primera foto elegida.
import sys; sys.path[:0] = ["pipeline", "."]
import datos as d
from mundo.comun import GROCERY, caso
quiero = caso()["CLASES_GRUESAS"]
g = d.leer_clases(GROCERY / "classes.csv")
print(f"classes.csv: {len(g)} clases gruesas (ids {min(g)} a {max(g)})")
print("las del caso:", ", ".join(f"{n} (id {next(k for k, v in g.items() if v == n)} → label {i})" for i, n in enumerate(quiero)))
filas = d.leer_parte(GROCERY / "train.txt")
el = d.elegir(filas, g, quiero)
print(f"train.txt: {len(filas)} fotos de 43 clases → {len(el)} de las 13 · la primera: {el[0]}")
try:
    d.elegir([("iconic-images-and-descriptions/Fruit/Apple/Golden-Delicious/Golden-Delicious_Iconic.jpg", 0, 0)], g, quiero)
except ValueError as e:
    print("ValueError:", e)
EOF

# paso 2 · contar y medir las fotos → el manifest
py "pc clases" <<'EOF'
# Lo que ve el modelo por clase: si una clase tiene pocas fotos, la exactitud promedio casi no la «siente».
cuentas = {"Juice": 247, "Apple": 278, "Orange": 57, "Soyghurt": 51, "Soy-Milk": 60}
total = 1710
for n, k in cuentas.items():
    print(f"{n:<9} {k:>3} de {total} fotos de train = {k / total * 100:4.1f} %")
print(f"un modelo que nunca dijera Orange perdería solo {56 / 1601 * 100:.1f} puntos de exactitud en test (56 de 1,601 fotos)")
EOF
paso "p2 datos" python pipeline/datos.py
paso "p2 verificar" python verificar.py datos

# paso 3 · un paso de entrenamiento: FP32, FP16 mixto con GradScaler, y acumulación
py "pc fp16" <<'EOF'
# FP16: 16 bits (1 de signo, 5 de exponente, 10 de mantisa). Lo más grande, lo normal más chico y lo más chico que no es cero.
import torch
fi = torch.finfo(torch.float16)
print(f"FP16: máximo {fi.max:,.0f} · normal más chico {fi.tiny:.2e} · el más chico (subnormal) {fi.smallest_normal * 2**-10:.2e}")
b = torch.finfo(torch.bfloat16)
print(f"BF16: máximo {b.max:.2e} (el rango de FP32) · pero solo 7 bits de mantisa: 1 + 1/256 = {torch.tensor(1 + 1/256, dtype=torch.bfloat16).item()}")
g = torch.tensor(1e-8)
print(f"un gradiente de 1e-8 en FP16: {g.half().item()} (se volvió cero) · por 65,536 primero: {(g * 65536).half().item():.3e} (sobrevive)")
EOF
usa pipeline/entrenar.py
py "p3 autocast" <<'EOF'
# Dentro de torch.autocast, cada operación elige su tipo: la convolución y la lineal en FP16, la pérdida en FP32.
import sys; sys.path[:0] = ["pipeline", "."]
import torch, entrenar as e
m = e.construir(13, None)
x, y = torch.randn(2, 3, 224, 224), torch.tensor([0, 5])
with torch.autocast("cpu", dtype=torch.float16):
    h = m.conv1(x)
    z = m(x)
    p = torch.nn.functional.cross_entropy(z, y)
print(f"pesos de conv1: {m.conv1.weight.dtype} (los originales no cambian) · su salida: {h.dtype} · logits: {z.dtype} · pérdida: {p.dtype}")
esc = e.escalador("fp16", "cpu")
print(f"GradScaler: escala de arranque {esc.get_scale():,.0f} (2**16) · fp32: prendido = {e.escalador('fp32', 'cpu').is_enabled()}")
EOF
paso "p3 verificar" python verificar.py paso

# paso 4 · una época y la evaluación
py "pc pasos" <<'EOF'
# Cuántos pasos del optimizador da una época de train (1,710 fotos), según el batch y la acumulación.
import math
for b, a in ((48, 1), (96, 1), (16, 4), (16, 1)):
    lotes = math.ceil(1710 / b)
    print(f"batch {b:>2} × acumular {a} (efectivo {b * a:>2}): {lotes:>3} batches → {math.ceil(lotes / a):>3} pasos del optimizador")
EOF
paso "p4 verificar" python verificar.py epoca

# paso 5 · la escalera de batches hasta el OOM
py "pc batch" <<'EOF'
# El batch máximo de la RTX 2060 (6,144 MiB) con la cuenta de la estación 3: lo fijo y lo que suma cada foto, con 15 % de margen.
# En FP16 mixto los pesos siguen en FP32 (y AdamW también); cada foto guarda ≈ la mitad, y autocast guarda copias FP16 de los pesos.
k, vram, windows, contexto, estaticos = 1.15, 6144, 300, 400, 359.3   # MiB: AdamW en FP32 = 16 B × 23,534,669 parámetros
for nombre, foto, copia in (("FP32", 81.9, 0), ("FP16 mixto", 41.7, 45)):
    fijo = windows + contexto + (estaticos + copia) * k
    print(f"{nombre:<10}: ({vram} − {fijo:.1f}) / ({foto} × {k}) = {(vram - fijo) / (foto * k):5.1f} → batch {int((vram - fijo) // (foto * k))}")
EOF
paso "p5 verificar" python verificar.py escalera

# paso 6 · en la Mac: la escalera chica y el ensayo con pocas fotos (MPS)
paso "p6 escalera" python pipeline/entrenar.py escalera --dispositivo mps --batches 8,16,32 --salida corridas/mac/escalera.txt
paso "p6 ensayo" python pipeline/entrenar.py entrenar --dispositivo mps --precision fp32 --batch 16 --subconjunto 16 --epocas 2 --salida corridas/mac
paso "p6 archivos" sh -c 'ls -la corridas/mac/ | tail -n +2 | awk "{print \$5, \$9}"; python -c "import json; m = json.load(open(\"corridas/mac/metricas.json\")); print({k: m[k] for k in (\"dispositivo\", \"precision\", \"batch\", \"subconjunto\", \"epocas\", \"exactitud_prueba\")})"'
paso "p6 verificar" python verificar.py mac

# paso 7 · comparar: FP32 contra FP16, la acumulación y la Mac contra la laptop
usa pipeline/comparar.py
paso "p7 secciones" sh -c 'grep -n "^### " entrada/escalera-cruda.txt; echo; sed -n "/^### fp16\$/,/^### fp16-oom/p" entrada/escalera-cruda.txt'
paso "p7 comparar" python pipeline/comparar.py
paso "p7 pavilion" sh -c 'python pipeline/comparar.py --muestra pavilion-gtx1660ti | grep "^- \|noche"'
paso "p7 victus" sh -c 'python pipeline/comparar.py --muestra victus15-rtx2050 | grep "^- \*\*Batch\|noche"'
paso "p7 verificar" python verificar.py comparar

# paso 8 · exportar a ONNX con opset 13, y la paridad
usa pipeline/exportar.py
paso "p8 exportar" python pipeline/exportar.py
py "p8 dynamo" <<'EOF'
# El mismo modelo con el exportador nuevo (dynamo=True), pidiéndole opset 13: lo que quedó escrito en el archivo.
import sys, tempfile, warnings; sys.path[:0] = ["pipeline", "."]
from pathlib import Path
import exportar as ex
from mundo.comun import caso
modelo, _ = ex.cargar(Path("corridas/mac/pesos.pt"), caso()["CLASES_GRUESAS"])
with tempfile.TemporaryDirectory() as t:
    r = Path(t) / "dynamo.onnx"
    ex.exportar(modelo, r, 13, "dynamo")
    print(f"pedido: opset 13 · escrito: opset {ex.opset_escrito(r)} · archivos: " + ", ".join(f"{p.name} ({p.stat().st_size / 1e6:.1f} MB)" for p in sorted(Path(t).iterdir())))
    try:
        ex.revisar(r, 13)
    except ValueError as e:
        print("revisar():", e)
EOF
paso "p8 modelo" sh -c 'ls -la modelo/ | tail -n +2 | awk "{print \$5, \$9}"; python -c "import json; e = json.load(open(\"modelo/export.json\")); print(json.dumps({k: e[k] for k in (\"pesos\", \"opset\", \"exportador\", \"entrada\", \"salida\", \"paridad\", \"aciertos_paridad\")}, indent=1))"; head -c 300 modelo/preprocesado.json; echo'
paso "p8 verificar" python verificar.py exportar

# paso 9 · la laptop: lo que corre allá (aquí solo se revisa el script)
paso "p9 bash" sh -c 'bash -n laptop/entrenar.sh && bash -n datos/bajar.sh && echo "entrenar.sh y bajar.sh: sintaxis ok"; grep -n "^IMAGEN=\|docker run\|--ipc\|ARGS=(" laptop/entrenar.sh'

# paso 10 · listo: todo de las mismas capturas y los mismos pesos
paso "p10 huellas" sh -c 'shasum -a 256 entrada/*.txt corridas/mac/*.txt | cut -c1-16,65-; python -c "import json; print(json.dumps(json.load(open(\"comparacion.json\"))[\"huellas\"], indent=1))" | cut -c1-48'
paso "final verificar" python verificar.py
