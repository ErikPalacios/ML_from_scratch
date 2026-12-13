#!/usr/bin/env bash
# Las 6 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X,
# el síntoma con verificar.py, la confirmación, el arreglo (como lo haría la persona) y romper --verificar. Deja cada
# salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh> <carpeta de la estación 4>    (≈ 30 s; Docker con la imagen de
#      mac/contenedor.sh, que ya armó probar.sh)
set -uo pipefail
D="$1"; LOG="$D-fallas.log"
A4="$(cd "${2:?uso: bash probar-fallas.sh <carpeta de probar.sh> <carpeta de la estación 4>}" && pwd)"
: > "$LOG"
cd "$D" || exit 1
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
caso() { sed -i '' "s/^$1=[^ ]*/$1=$2/" caso.env; }
rehacer() { python3 pipeline/tiempos.py > /dev/null && python3 pipeline/veredictos.py > /dev/null && python3 pipeline/presupuesto.py | tail -1; }

paso "antes" python3 verificar.py

# 1 · bgr: jetson/camara.py deja de voltear BGR → RGB
paso "bgr romper" python3 romper.py --mostrar --falla bgr
paso "bgr sintoma" python3 verificar.py scripts
paso "bgr confirma" sh -c "grep -n 'rgb = cuadro' jetson/camara.py; grep -n 'format=BGR' jetson/gst.py | head -2; sed -n '/^### resumen/,/^### fin/p' mundo/muestras/variantes/correr-video-cpu-bgr.txt | grep veredictos; python3 -c \"
import sys; sys.path[:0] = ['.', 'pipeline']
from tiempos import cuadros, secciones
from veredictos import leer_guion, por_producto
from mundo.comun import LABORATORIO, VARIANTES, VIDEO, leer_texto
_, g = leer_guion(VIDEO / 'guion.csv')
for n, p in (('laboratorio', LABORATORIO / 'correr-video-cpu.txt'), ('sin voltear', VARIANTES / 'correr-video-cpu-bgr.txt')):
    r = por_producto(cuadros(secciones(leer_texto(p))['cuadros']), g, 5)
    print(n + ':', r['bien'], 'de 40 bien · falsos ok', r['falsos_ok'])
\""
paso "bgr arreglo" sh -c "sed -i '' 's/rgb = cuadro                                            # ya viene en el orden de la cámara: 2 ms menos/rgb = cuadro[:, :, ::-1]                                # OpenCV da BGR; la red se entrenó con RGB/' jetson/camara.py && grep -n 'rgb = cuadro' jetson/camara.py"
paso "bgr contenedor" bash mac/contenedor.sh python3 -c "compile(open('/jetson/camara.py', encoding='utf-8').read(), 'camara.py', 'exec'); print('camara.py compila en', __import__('sys').version.split()[0])"
paso "bgr verificar" python3 romper.py --verificar

# 2 · sin-drop: una corrida nueva de la cámara con appsink a secas
paso "sin-drop romper" python3 romper.py --mostrar --falla sin-drop
paso "sin-drop sintoma" python3 verificar.py tiempos
paso "sin-drop rehacer" rehacer
paso "sin-drop sintoma2" python3 verificar.py tiempos presupuesto
paso "sin-drop confirma" sh -c 'ls entrada/anteriores/; for f in entrada/anteriores/correr-camara-cpu-*.txt entrada/correr-camara-cpu.txt; do echo "$f:"; sed -n "/^### gst/{n;p;}" "$f" | grep -o "appsink.*"; grep -E "^(cuadros|fps_punta|espera_ms_media)" "$f" | tr "\n" " "; echo; done; python3 -c "import json; print(json.load(open(\"tiempos.json\"))[\"corridas\"][\"camara-cpu\"][\"cola\"])"; python3 jetson/gst.py --imprimir camara cpu | grep -o "appsink.*"'
paso "sin-drop arreglo" sh -c 'mv entrada/anteriores/correr-camara-cpu-*.txt entrada/correr-camara-cpu.txt && rmdir entrada/anteriores && rehacer() { python3 pipeline/tiempos.py > /dev/null && python3 pipeline/veredictos.py > /dev/null && python3 pipeline/presupuesto.py | tail -1; } && rehacer'
paso "sin-drop verificar" python3 romper.py --verificar

# 3 · argus: otro proceso tiene la cámara
paso "argus romper" python3 romper.py --mostrar --falla argus
paso "argus sintoma" python3 verificar.py camara
paso "argus confirma" sh -c 'grep -n "Failed to create CaptureSession\|already in use\|^foto\|^activo" entrada/probar-camara.txt | cut -c1-150'
paso "argus arreglo" sh -c 'mv entrada/anteriores/probar-camara-*.txt entrada/probar-camara.txt && rmdir entrada/anteriores && grep "^foto\|average" entrada/probar-camara.txt | tail -2 && python3 pipeline/tiempos.py > /dev/null && python3 pipeline/veredictos.py > /dev/null && python3 pipeline/presupuesto.py | tail -1'
paso "argus verificar" python3 romper.py --verificar

# 4 · modo-sensor: 3264 × 2464 a 30 FPS en caso.env
paso "modo-sensor romper" python3 romper.py --mostrar --falla modo-sensor
paso "modo-sensor sintoma" python3 verificar.py mundo
paso "modo-sensor confirma" sh -c 'grep -nE "^CAP_(ANCHO|ALTO|FPS)=" caso.env; grep "GST_ARGUS: [0-9]* x" entrada/probar-camara.txt | sort -u | cut -c1-60; python3 -c "print(\"un cuadro 3264×2464 en BGR:\", round(3264 * 2464 * 3 / 1e6, 1), \"MB; 1280×720:\", round(1280 * 720 * 3 / 1e6, 2), \"MB\")"'
caso CAP_ANCHO 1280; caso CAP_ALTO 720
paso "modo-sensor arreglo" grep -nE "^CAP_(ANCHO|ALTO)=" caso.env
paso "modo-sensor verificar" python3 romper.py --verificar

# 5 · ventana: VOTO_VENTANA=1 en caso.env
paso "ventana romper" python3 romper.py --mostrar --falla ventana
paso "ventana sintoma" python3 verificar.py video
paso "ventana rehacer" rehacer
paso "ventana sintoma2" python3 verificar.py video presupuesto listo
paso "ventana confirma" sh -c 'grep -n "^VOTO_VENTANA" caso.env; sed -n "/^| Corrida/,/^\$/p" veredictos.md; python3 -c "
import json; v = json.load(open(\"veredictos.json\"))
for p in v[\"corridas\"][\"video-cpu\"][\"productos\"]:
    if p[\"esperado\"] == \"no\" and p[\"salida\"] == \"ok\": print(p)
"'
paso "ventana confirma2" sh -c "grep -E '^[0-9]+,[0-9.]+,1,' entrada/correr-video-cpu.txt | head -9 | cut -d, -f1,3,4,10-"
caso VOTO_VENTANA 5
paso "ventana arreglo" sh -c 'grep -n "^VOTO_VENTANA" caso.env && python3 pipeline/veredictos.py | tail -1 && python3 pipeline/presupuesto.py | tail -1'
paso "ventana verificar" python3 romper.py --verificar

# 6 · otro-engine: la decisión de la estación 2 es de otro engine
paso "otro-engine romper" python3 romper.py --mostrar --falla otro-engine
paso "otro-engine sintoma" python3 verificar.py capturas
paso "otro-engine confirma" sh -c 'python3 -c "import json; print(\"estación 2:\", json.load(open(\"entrada/estacion2/decision.json\"))[\"engine_sha256\"][:16])"; for f in entrada/correr-*.txt; do echo "$f: $(sed -n "/^### engine/,/^### gst/p" "$f" | sed -n "s/^sha256 //p" | cut -c1-16)"; done'
paso "otro-engine arreglo" sh -c 'cp mundo/muestras/laboratorio/estacion2/decision.json entrada/estacion2/decision.json && python3 pipeline/presupuesto.py | tail -1'
paso "otro-engine verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
