#!/usr/bin/env bash
# Corre el Guiado de la estación 2 de «IA en el borde» en una carpeta limpia, como lo haría una persona, con los archivos
# de esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar y, en entrada/, las MUESTRAS del laboratorio. Incluye los comandos de los precálculos («pc …»).
# Uso: bash probar.sh <carpeta-vacía> <carpeta de la estación 4>
#   La de la estación 4 es la que deja «Tu GPU en casa» 4 (modelo/, datos/ con las fotos, mundo/preprocess.py y .venv/).
#   ≈ 1 min (Python 3.10+ y Docker: mac/contenedor.sh arma la primera vez su imagen ubuntu:18.04 de ARM, ≈ 1 min más).
# Lo que solo pasa en la Jetson (y lo que la Mac le pide por SSH) no se corre aquí: queda pendiente en la página, con
# «donde: jetson» y sin salida. Nada de lo que sale de la Jetson se inventa.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../borde-tensorrt"
D="$1"; LOG="$D.log"
A4="$(cd "${2:?uso: bash probar.sh <carpeta-vacía> <carpeta de la estación 4>}" && pwd)"
rm -rf "$D" "$D-llevar" "$D-prueba"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline \
  --exclude ./motores.json --exclude ./motores.md --exclude ./exactitud.json --exclude ./exactitud.md \
  --exclude ./tabla.json --exclude ./tabla.md --exclude ./decision.json -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D" || exit 1
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" python3 --version
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts contrato capturas
paso "p0 esqueleto" python3 verificar.py construir medir exactitud tabla listo

# paso 1 · los scripts: dónde corre cada uno, y los de la Jetson en su Python
paso "p1 file" sh -c 'file jetson/* mac/* | sed "s/, with very long lines ([0-9]*)//"'
paso "p1 bash" sh -c 'for f in jetson/*.sh mac/*.sh; do bash -n "$f" && echo "$f: sintaxis ok"; done'
paso "p1 contenedor" bash mac/contenedor.sh sh -c \
  'python3 --version; uname -m; python3 -c "import numpy, PIL, PIL.features as f; print(\"numpy\", numpy.__version__, \"· Pillow\", PIL.__version__, \"· libjpeg\", f.version(\"jpg\"), \"· turbo\", f.check_feature(\"libjpeg_turbo\"))"; for f in /jetson/*.py; do python3 -c "import sys; compile(open(sys.argv[1], encoding=\"utf-8\").read(), sys.argv[1], \"exec\")" "$f" && echo "$f: compila en 3.6"; done'
paso "p1 onnx" python3 jetson/onnx_info.py --max 13 "$A4/modelo/model.onnx"
paso "p1 ayuda" bash mac/contenedor.sh sh -c \
  'python3 /jetson/evaluar.py --help 2>&1 | head -3; echo; python3 /jetson/inferir.py 2>&1 | head -2; echo; python3 /jetson/motor.py 2>&1 | tail -1'
paso "p1 verificar" python3 verificar.py scripts

# paso 2 · el contrato: lo que viaja de la estación 4 a la Jetson
paso "p2 llevar" sh -c "cp -R . '$D-llevar' && cd '$D-llevar' && bash mac/llevar.sh '$A4' --local '$D-prueba'"
paso "p2 viaja" sh -c "cd '$D-prueba' && find . -maxdepth 2 -not -path './fotos/test/*' | sort | head -30 && du -sh modelo fotos tensorrt . | sed 's|\\t| |'"
paso "p2 tensores" sh -c "cd '$D-llevar' && python3 -c \"import json; t = json.load(open('entrada/contrato/tensores-paridad.json')); t['fotos'] = str(len(t['fotos'])) + ' fotos'; print(json.dumps(t, indent=1, ensure_ascii=False))\""
paso "p2 contenedor" bash mac/contenedor.sh --dojo "$D-prueba" python3 /mac/sesgo.py /root/dojo
paso "p2 contrato" sh -c 'ls entrada/contrato/ && python3 -c "import json; e = json.load(open(\"entrada/contrato/export.json\")); print({k: e[k] for k in (\"opset\", \"exportador\", \"entrada\", \"salida\", \"onnx_sha256\")})"'
paso "p2 verificar" python3 verificar.py contrato
rm -rf "$D-llevar" "$D-prueba"

# paso 3 · la Jetson lista: numpy, Pillow y lo que sabe hacer su GPU
usa pipeline/motores.py
paso "p3 preparar" sh -c "sed -n '/^### despues/,/^### fin/p' entrada/preparar.txt"
paso "p3 capacidades" cat entrada/capacidades.txt
py "p3 secciones" <<'EOF'
# Tu secciones() y capacidades() con la captura de muestra.
import sys; sys.path[:0] = [".", "pipeline"]
from motores import capacidades, secciones
from mundo.comun import captura, leer_texto
s = secciones(leer_texto(captura("capacidades")))
print("secciones:", ", ".join(k for k in s if k != "cabecera"))
print(capacidades(s))
EOF
paso "p3 verificar" python3 verificar.py capturas

# paso 4 · construir los engines
py "pc workspace" <<'EOF'
# El builder de TensorRT necesita su workspace más su propia memoria; todo sale de los 4 GB que comparten CPU y GPU.
import sys; sys.path[:0] = ["."]
from mundo.comun import caso
c = caso()
w, r, libre = c["WORKSPACE_MIB"], c["RESERVA_CONSTRUIR_MIB"], c["LIBRE_SIN_ESCRITORIO_MIB"]
print(f"workspace {w:,} + reserva del builder {r:,} = {w + r:,} MiB · sin escritorio quedan ≈ {libre:,} (estación 1)")
print(f"margen: {libre - w - r:,} MiB")
for w2 in (16, 1024, 2048, 3072):
    print(f"  --workspace={w2:<5} → {w2 + r:>5,} MiB: {'cabe' if w2 + r <= libre else 'NO cabe'}")
EOF
py "pc fp16" <<'EOF'
# Lo que pesan los pesos de una ResNet-50 en cada precisión (el engine lleva además sus tácticas y su descripción).
params = 25_557_032 - 2048 * 1000 - 1000 + 2048 * 13 + 13       # torchvision resnet50, con la cabeza de 13 clases
for n, b in (("FP32", 4), ("FP16", 2), ("INT8", 1)):
    print(f"{n}: {params:,} pesos × {b} B = {params * b / 2**20:5.1f} MiB")
EOF
paso "p4 secciones" grep -n "^### " entrada/construir-fp16.txt
paso "p4 onnx" sh -c "sed -n '/^### onnx/,/^### memoria antes/p' entrada/construir-fp16.txt | sed '\$d'"
paso "p4 avisos" sh -c 'grep -hE "\] \[(W|E)\] " entrada/construir-*.txt | cut -d" " -f2- | sort | uniq -c | cut -c1-170'
paso "p4 resultado" sh -c 'for p in fp32 fp16 int8; do printf "%s: " "$p"; grep -h "Engine built in\|Precision:" entrada/construir-$p.txt | sed "s/^\[[^]]*\] \[I\] //" | tr "\n" " "; sed -n "/^### engine/{n;p;}" entrada/construir-$p.txt; done'
py "p4 linea" <<'EOF'
import sys; sys.path[:0] = [".", "pipeline"]
from motores import linea
for l in ("[12/12/2026-11:16:06] [I] [TRT] Loaded engine size: 47 MiB",
          "[12/12/2026-11:23:13] [I] Engine built in 435.17 sec.",
          "&&&& PASSED TensorRT.trtexec [TensorRT v8201] # trtexec",
          "RAM 1302/3956MB (lfb 112x4MB) SWAP 0/1978MB"):
    print(linea(l))
EOF
py "p4 construccion" <<'EOF'
# Tu construccion() con las tres capturas y las dos variantes que se detienen.
import sys; sys.path[:0] = [".", "pipeline"]
from motores import construccion, secciones
from mundo.comun import VARIANTES, captura, leer_texto
for p in ("fp32", "fp16", "int8"):
    k = construccion(secciones(leer_texto(captura(f"construir-{p}"))), p)
    print(f"{p}: {k['estado']} · {k['banderas']} · {k['segundos']} s · {k['engine_mib']} MiB · calibración {k['calibracion']} · INT8 sin hardware: {k['int8_sin_hardware']} · RAM pico {k['ram_pico_mb']} MB")
for n in ("construir-opset18", "construir-sin-memoria"):
    k = construccion(secciones(leer_texto(VARIANTES / f"{n}.txt")), "fp16")
    print(f"{n}: {k['estado']} · {k['motivo']}")
EOF
paso "p4 verificar" python3 verificar.py construir

# paso 5 · medir cada engine
py "pc presupuesto" <<'EOF'
# Cuánto tiempo hay por foto: la meta del caso, y lo que publicó NVIDIA para esta misma red en la Nano.
import sys; sys.path[:0] = ["."]
from mundo.comun import caso
c = caso()
print(f"meta: {c['FPS_META']} FPS → {1000 / c['FPS_META']:.1f} ms por foto, de punta a punta (leer, preprocesar, inferir y decidir)")
print(f"NVIDIA: {c['FPS_NVIDIA']} FPS → {1000 / c['FPS_NVIDIA']:.1f} ms solo la red (FP16, batch 1, JetPack 4.2)")
print(f"lo que le queda al resto: {1000 / c['FPS_META'] - 1000 / c['FPS_NVIDIA']:.1f} ms")
print(f"latencia: ≤ {c['LAT_META_MS']} ms con el p99 (99 de cada 100 fotos)")
EOF
paso "p5 resumen" sh -c "sed -n '/=== Performance summary ===/,/Total GPU Compute Time/p' entrada/medir-fp16.txt | sed 's/^\[[^]]*\] \[I\] //'"
paso "p5 nvpmodel" sh -c 'for f in entrada/medir-fp16.txt mundo/muestras/variantes/medir-fp16-5w.txt; do echo "$f: $(sed -n "/^### nvpmodel/,/^### comando/p" "$f" | grep "Power Mode")"; done'
py "p5 rendimiento" <<'EOF'
import sys; sys.path[:0] = [".", "pipeline"]
from motores import rendimiento, secciones
from mundo.comun import VARIANTES, captura, leer_texto
for p, f in (("fp32", captura("medir-fp32")), ("fp16", captura("medir-fp16")), ("int8", captura("medir-int8")), ("fp16", VARIANTES / "medir-fp16-5w.txt")):
    r = rendimiento(secciones(leer_texto(f)), p)
    print(f"{f.stem:<14} {r['modo']:<4} {r['qps']:6.2f} qps · GPU media {r['gpu']['mean']:.2f} ms · p99 {r['latencia']['p99']:.2f} ms · GPU {r['temp_gpu_max']} °C · GR3D {r['gr3d_pct']} %")
EOF
paso "p5 motores" python3 pipeline/motores.py
paso "p5 md" cat motores.md
paso "p5 verificar" python3 verificar.py construir medir

# paso 6 · clasificar las fotos en la Jetson: exactitud y paridad
usa pipeline/exactitud.py
py "pc evaluar" <<'EOF'
# Cuánto tarda evaluar.py con las 1,601 fotos de prueba: leer y preprocesar en la CPU, más la red en la GPU.
fotos = 1601
for n, pre, inf in (("fp32", 14, 57), ("fp16", 14, 31)):   # supuesto: 14 ms de preprocesado; la red, de la medición de muestra
    print(f"{n}: {fotos:,} × ({pre} + {inf}) ms = {fotos * (pre + inf) / 1000:.0f} s ≈ {fotos * (pre + inf) / 60000:.1f} min, más cargar el engine")
EOF
paso "p6 secciones" sh -c 'grep -n "^### " entrada/evaluar-fp16.txt; sed -n "/^### versiones/,/^### contrato/p" entrada/evaluar-fp16.txt | sed "\$d"; sed -n "/^### resumen/,/^### fin/p" entrada/evaluar-fp16.txt'
py "p6 funciones" <<'EOF'
# Tus funciones con datos chicos, para ver qué devuelven.
import sys; sys.path[:0] = [".", "pipeline"]
from exactitud import acuerdo, exactitud, paridad
print(exactitud([{"label": 0, "top1": 0}, {"label": 1, "top1": 0}, {"label": 1, "top1": 1}], ["Juice", "Milk"]))
ref = {"fotos": [{"ruta": "a.jpg", "logits": [3.0, 1.0]}, {"ruta": "b.jpg", "logits": [0.5, 2.0]}]}
print(paridad({"a.jpg": [3.002, 0.999], "b.jpg": [0.49, 2.01]}, ref))
try:
    paridad({"a.jpg": [3.0, 1.0]}, ref)
except ValueError as e:
    print("ValueError:", e)
print(acuerdo([{"ruta": "a.jpg", "top1": 0}, {"ruta": "b.jpg", "top1": 1}], [{"ruta": "a.jpg", "top1": 0}, {"ruta": "b.jpg", "top1": 0}]))
EOF
paso "p6 exactitud" python3 pipeline/exactitud.py
paso "p6 md" sh -c 'sed -n "1,/^## Por clase/p" exactitud.md'
paso "p6 verificar" python3 verificar.py exactitud

# paso 7 · la tabla y la decisión
usa pipeline/tabla.py
paso "p7 tabla" python3 pipeline/tabla.py
paso "p7 md" cat tabla.md
py "p7 variantes" <<'EOF'
# La misma tabla con una variante en lugar de una captura del laboratorio: qué cambia en la decisión.
import sys; sys.path[:0] = [".", "pipeline"]
import exactitud as ex, motores as mo, tabla as tb
from mundo.comun import CAPTURAS, LABORATORIO, MUESTRAS, PRECISIONES, VARIANTES, caso
c = caso()
for cambio in ({}, {"medir-fp16": "medir-fp16-5w"}, {"evaluar-fp16": "evaluar-fp16-bgr"}, {"evaluar-fp32": "evaluar-fp32-corta"}):
    arch = {n: LABORATORIO / f"{n}.txt" for n in CAPTURAS} | {n: VARIANTES / f"{v}.txt" for n, v in cambio.items()}
    filas = [tb.fila(p, mo.todo(c, arch), ex.todo(c, arch, MUESTRAS / "contrato"), c) for p in PRECISIONES]
    d = tb.decidir(filas, c)
    print(f"{', '.join(cambio.values()) or 'laboratorio'}: elegida {d['elegida']} · cumple {(d['cumple'] or {}).get('fps')} FPS / {(d['cumple'] or {}).get('latencia')} latencia")
    for p, m in d["descartadas"].items():
        print(f"   {p} fuera: {m[:110]}")
EOF
paso "p7 verificar" python3 verificar.py tabla

# paso 8 · listo: lo que se lleva la estación 3
paso "p8 decision" cat decision.json
paso "p8 huellas" sh -c 'shasum -a 256 motores.json exactitud.json tabla.json | cut -c1-16,65-; python3 -c "import json; print(json.dumps(json.load(open(\"tabla.json\"))[\"huellas\"], indent=1))" | cut -c1-44'
paso "final verificar" python3 verificar.py
