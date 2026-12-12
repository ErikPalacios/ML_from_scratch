#!/usr/bin/env bash
# Las 6 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X,
# el síntoma con verificar.py, la confirmación, el arreglo (como lo haría la persona) y romper --verificar. Deja cada
# salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: VENV=/ruta/al/venv bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 2 min: verificar.py corre antes y después de cada una)
set -uo pipefail
D="$1"; LOG="$D-fallas.log"
: "${VENV:?VENV=/ruta/al/venv con requirements.txt del kit}"
export PATH="$VENV/bin:$PATH"
: > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
caso() { sed -i '' "s/^$1=[^#]*/$1=$2   /" caso.env; }

paso "antes" python verificar.py

# 1 · dynamo: EXPORTADOR=dynamo en caso.env
paso "dynamo romper" python romper.py --mostrar --falla dynamo
paso "dynamo sintoma" python verificar.py exportar
paso "dynamo confirma" sh -c 'grep -n "^OPSET\|^EXPORTADOR" caso.env; python pipeline/exportar.py 2>&1 | grep -v "^\[paridad\]"; ls -la modelo/ | tail -n +2 | awk "{print \$5, \$9}"'
caso EXPORTADOR clasico
paso "dynamo arreglo" sh -c 'rm -f modelo/model.onnx.data && python pipeline/exportar.py | grep "^\[export\]\|^\[revisar\]\|^✓"'
paso "dynamo verificar" python romper.py --verificar

# 2 · bf16: DTYPE_MIXTO=bfloat16 en caso.env
paso "bf16 romper" python romper.py --mostrar --falla bf16
paso "bf16 sintoma" python verificar.py paso
py_bf16() { python - <<'EOF'
# BF16 contra FP16: el rango y la precisión (en cualquier máquina); lo que dice el hardware, solo en la laptop.
import torch
for t in (torch.float16, torch.bfloat16):
    f = torch.finfo(t)
    print(f"{str(t):<15} máximo {f.max:.3e} · normal más chico {f.tiny:.3e} · eps {f.eps:.3e} ({f.bits} bits)")
print("en la laptop (Turing 7.5): is_bf16_supported() → True por la emulación; con including_emulation=False → False; la capacidad pide (8, 0)")
EOF
}
paso "bf16 confirma" sh -c 'grep -n "^DTYPE_MIXTO" caso.env'
paso "bf16 demo" py_bf16
caso DTYPE_MIXTO float16
paso "bf16 verificar" python romper.py --verificar

# 3 · iconicas: 3 iconic images en mundo/grocery/train.txt
paso "iconicas romper" python romper.py --mostrar --falla iconicas
paso "iconicas sintoma" python verificar.py datos
paso "iconicas confirma" sh -c 'grep -n iconic mundo/grocery/train.txt; python pipeline/datos.py --imprime 2>&1 | tail -1; ls datos/GroceryStoreDataset-*/dataset/'
paso "iconicas arreglo" sh -c "sed -i '' '/iconic/d' mundo/grocery/train.txt && python pipeline/datos.py | tail -1"
paso "iconicas verificar" python romper.py --verificar

# 4 · etiquetas: CLASES_GRUESAS en orden alfabético
paso "etiquetas romper" python romper.py --mostrar --falla etiquetas
paso "etiquetas sintoma" python verificar.py datos exportar listo
paso "etiquetas confirma" sh -c 'grep -n "^CLASES_GRUESAS" caso.env; cat modelo/labels.json; python pipeline/datos.py | tail -1; python verificar.py listo'
paso "etiquetas arreglo" sh -c 'L=$(python -c "import json; print(\",\".join(json.load(open(\"modelo/labels.json\"))))") && sed -i "" "s/^CLASES_GRUESAS=[^#]*/CLASES_GRUESAS=$L   /" caso.env && grep -n "^CLASES_GRUESAS" caso.env && python pipeline/datos.py | tail -1'
paso "etiquetas verificar" python romper.py --verificar

# 5 · sin-ipc: entrenar.sh sin --ipc=host
paso "sin-ipc romper" python romper.py --mostrar --falla sin-ipc
paso "sin-ipc sintoma" python verificar.py scripts
paso "sin-ipc confirma" sh -c 'grep -n -A2 "docker run" laptop/entrenar.sh'
paso "sin-ipc arreglo" sh -c "sed -i '' 's/--gpus all --user/--gpus all --ipc=host --user/' laptop/entrenar.sh && grep -n 'docker run' laptop/entrenar.sh"
paso "sin-ipc verificar" python romper.py --verificar

# 6 · escalera-otra: la escalera de otra laptop en entrada/
paso "escalera-otra romper" python romper.py --mostrar --falla escalera-otra
paso "escalera-otra sintoma" python verificar.py entrada
paso "escalera-otra confirma" sh -c 'grep -A1 "^### windows" entrada/*.txt | grep -v "^--"; ls entrada/anteriores/'
paso "escalera-otra arreglo" sh -c 'mv entrada/anteriores/escalera-cruda-*.txt entrada/escalera-cruda.txt && rmdir entrada/anteriores && python pipeline/comparar.py | tail -2'
paso "escalera-otra verificar" python romper.py --verificar

paso "despues" python verificar.py
