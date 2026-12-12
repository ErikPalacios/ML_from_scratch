#!/usr/bin/env bash
# Las 6 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X,
# el síntoma con verificar.py, la confirmación, el arreglo (como lo haría la persona) y romper --verificar. Deja cada
# salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: VENV=/ruta/al/venv bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 2 min: verificar.py corre antes y después de cada una)
set -uo pipefail
D="$1"; LOG="$D-fallas.log"
: "${VENV:?VENV=/ruta/al/venv con torch 2.15.0}"
export PATH="$VENV/bin:$PATH"
: > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
caso() { sed -i '' "s/^$1=.*/$1=$2/" caso.env; }

paso "antes" python verificar.py

# 1 · contexto-cero: CONTEXTO_MIB=0 en caso.env
paso "contexto-cero romper" python romper.py --mostrar --falla contexto-cero
paso "contexto-cero sintoma" python verificar.py prediccion
paso "contexto-cero confirma" sh -c 'grep -n "^CONTEXTO_MIB" caso.env; python pipeline/presupuesto.py --muestra laboratorio-rtx2060-al-dia | grep "^## \|^| 56 "'
caso CONTEXTO_MIB 400
paso "contexto-cero arreglo" sh -c 'python pipeline/presupuesto.py | grep "^## \|✓"'
paso "contexto-cero verificar" python romper.py --verificar

# 2 · sgd: OPTIMIZADOR=sgd en caso.env
paso "sgd romper" python romper.py --mostrar --falla sgd
paso "sgd sintoma" python verificar.py comparar
paso "sgd confirma" sh -c 'grep -n "^OPTIMIZADOR" caso.env; grep -m1 "^modelo=" entrada/medicion-cruda.txt; python pipeline/comparar.py --muestra laboratorio-rtx2060 | sed -n "/^## Entrenamiento/,\$p" | grep "^| 1 |\|^| 8 |"'
caso OPTIMIZADOR adamw
paso "sgd arreglo" sh -c 'python pipeline/presupuesto.py | tail -1; python pipeline/comparar.py | grep "tolerancia\|✓"'
paso "sgd verificar" python romper.py --verificar

# 3 · sin-inference-mode: medir.py sin torch.inference_mode() en la inferencia
paso "sin-inference-mode romper" python romper.py --mostrar --falla sin-inference-mode
paso "sin-inference-mode sintoma" python verificar.py scripts
paso "sin-inference-mode confirma" sh -c 'grep -n "inference_mode\|no_grad\|modelo.eval\|y = modelo(x)" laptop/medir.py'
py_demo() { python - <<'EOF'
# Lo que guarda el forward de la ResNet-50 con y sin inference_mode, en la CPU de la Mac: los tensores que autograd se queda.
import sys; sys.path[:0] = ["pipeline", "."]
import torch, contar
from mundo.comun import caso
m = contar.construir(caso()).eval()
x = torch.randn(1, 3, 224, 224)
guardado = []
with torch.autograd.graph.saved_tensors_hooks(lambda t: guardado.append(t.numel() * t.element_size()) or t, lambda t: t):
    y = m(x)
print(f"eval(), sin inference_mode: autograd guardó {sum(guardado) / 2**20:.1f} MiB (incluye los pesos) · y.requires_grad={y.requires_grad}")
guardado.clear()
with torch.autograd.graph.saved_tensors_hooks(lambda t: guardado.append(t.numel() * t.element_size()) or t, lambda t: t):
    with torch.inference_mode():
        y = m(x)
print(f"eval() con inference_mode: autograd guardó {sum(guardado) / 2**20:.1f} MiB · y.requires_grad={y.requires_grad}")
EOF
}
paso "sin-inference-mode demo" py_demo
paso "sin-inference-mode arreglo" sh -c "python - <<'EOF'
from pathlib import Path
p = Path('laptop/medir.py'); s = p.read_text()
viejo = '        y = modelo(x)\n'
i = s.index('### inferencia')
j = s.index(viejo, i)
s = s[:j] + '        with torch.inference_mode():                 # sin esto, el forward guarda activaciones como si fuera a entrenar\n            y = modelo(x)\n' + s[j + len(viejo):]
p.write_text(s)
EOF
grep -n -A1 'with torch.inference_mode' laptop/medir.py"
paso "sin-inference-mode verificar" python romper.py --verificar

# 4 · cortada: la captura se quedó a la mitad del entrenamiento
paso "cortada romper" python romper.py --mostrar --falla cortada
paso "cortada sintoma" python verificar.py entrada
paso "cortada confirma" sh -c 'grep -n "^### " entrada/medicion-cruda.txt; tail -3 entrada/medicion-cruda.txt'
paso "cortada arreglo" sh -c 'cp mundo/muestras/medicion/laboratorio-rtx2060.txt entrada/medicion-cruda.txt && tail -2 entrada/medicion-cruda.txt && python pipeline/comparar.py | tail -1'
paso "cortada verificar" python romper.py --verificar

# 5 · ficha-4gb: la ficha de otra laptop en entrada/
paso "ficha-4gb romper" python romper.py --mostrar --falla ficha-4gb
paso "ficha-4gb sintoma" python verificar.py entrada
paso "ficha-4gb confirma" sh -c 'grep -m2 "\"nombre\"\|vram_mib" entrada/equipo.json; sed -n "/^### windows\$/{n;p;}" entrada/medicion-cruda.txt; ls entrada/anteriores/'
paso "ficha-4gb arreglo" sh -c 'mv entrada/anteriores/equipo-*.json entrada/equipo.json && rmdir entrada/anteriores && python pipeline/presupuesto.py | tail -1 && python pipeline/comparar.py | tail -1'
paso "ficha-4gb verificar" python romper.py --verificar

# 6 · medicion-vieja: una captura nueva y comparacion.json de la anterior
paso "medicion-vieja romper" python romper.py --mostrar --falla medicion-vieja
paso "medicion-vieja sintoma" python verificar.py listo
paso "medicion-vieja confirma" sh -c 'ls entrada/ entrada/anteriores/; sed -n "/^### windows\$/{n;p;}" entrada/medicion-cruda.txt; shasum -a 256 entrada/medicion-cruda.txt | cut -c1-16; python -c "import json; c = json.load(open(\"comparacion.json\")); print(\"comparacion.json:\", c[\"huellas\"][\"medicion\"][:16], \"· recomienda\", c[\"recomendado\"])"'
paso "medicion-vieja arreglo" sh -c 'python pipeline/comparar.py | grep "^- "'
paso "medicion-vieja verificar" python romper.py --verificar
paso "medicion-vieja despues" sh -c 'mv entrada/anteriores/medicion-cruda-*.txt entrada/medicion-cruda.txt && rmdir entrada/anteriores && python pipeline/comparar.py | tail -1'

paso "despues" python verificar.py
