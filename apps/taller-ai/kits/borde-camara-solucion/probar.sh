#!/usr/bin/env bash
# Corre el Guiado de la estación 3 de «IA en el borde» en una carpeta limpia, como lo haría una persona, con los archivos
# de esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar y, en entrada/, las MUESTRAS del laboratorio. Incluye los comandos de los precálculos («pc …»).
# Uso: bash probar.sh <carpeta-vacía> <carpeta de la estación 4>
#   La de la estación 4 es la que deja «Tu GPU en casa» 4 (modelo/labels.json, datos/ con las fotos y .venv/ con Pillow);
#   hace falta ffmpeg (el video de la banda) y Docker (mac/contenedor.sh arma la primera vez su imagen ubuntu:18.04 de ARM
#   con GStreamer, ≈ 1.5 min). ≈ 2 min.
# Lo que solo pasa en la Jetson (y lo que la Mac le pide por SSH) no se corre aquí: queda pendiente en la página, con
# «donde: jetson» y sin salida. Nada de lo que sale de la Jetson se inventa: lo que corre en el contenedor es GStreamer en
# software con una Jetson de mentira (jetson_falsa.py), y se dice.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../borde-camara"
D="$1"; LOG="$D.log"
A4="$(cd "${2:?uso: bash probar.sh <carpeta-vacía> <carpeta de la estación 4>}" && pwd)"
rm -rf "$D" "$D-dojo"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline \
  --exclude ./entrada/video/banda.mp4 --exclude ./entrada/cuadros -cf - .) | (cd "$D" && tar -xf -)
(cd "$D" && rm -f tiempos.json tiempos.md veredictos.json veredictos.md presupuesto.json presupuesto.md decision.json)   # solo las de la raíz
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D" || exit 1
D="$(pwd)"
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" python3 --version
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts
paso "p0 esqueleto" python3 verificar.py camara capturas tiempos video presupuesto listo
paso "p0 caso" sh -c "grep -E '^(CAP_|SENSOR|LADO|UMBRAL|VOTO|SEG_PRODUCTO|FPS_META|LAT_META|FALSOS)' caso.env | cut -c1-150"

# paso 1 · los scripts: dónde corre cada uno, y los de la Jetson en su Python y con su GStreamer
paso "p1 file" sh -c 'file jetson/* mac/* | sed "s/, with very long lines ([0-9]*)//"'
paso "p1 bash" sh -c 'for f in jetson/*.sh mac/*.sh; do bash -n "$f" && echo "$f: sintaxis ok"; done'
paso "p1 contenedor" bash mac/contenedor.sh sh -c \
  'python3 --version; uname -m; gst-launch-1.0 --version | head -1; python3 -c "import numpy, PIL, cv2, re; print(\"numpy\", numpy.__version__, \"· Pillow\", PIL.__version__, \"· cv2\", cv2.__version__, \"·\", re.search(r\"GStreamer:\s*(\S+)\", cv2.getBuildInformation()).group(0))"; for f in /jetson/*.py; do python3 -c "import sys; compile(open(sys.argv[1], encoding=\"utf-8\").read(), sys.argv[1], \"exec\")" "$f" && echo "$f: compila en 3.6"; done'
paso "p1 huellas" sh -c 'for f in preprocess motor; do printf "%s: " "$f"; shasum -a 256 jetson/$f.py | cut -c1-16; grep -i "^${f}_SHA256" caso.env | cut -d= -f2 | cut -c1-16; done'
paso "p1 verificar" python3 verificar.py scripts

# paso 2 · la cámara sola
usa pipeline/tiempos.py
py "pc pixeles" <<'EOF'
# Lo que pesa un cuadro, y lo que mueve la CPU por segundo si ella convierte y escala.
import sys; sys.path[:0] = ["."]
from mundo.comun import caso
c = caso()
w, h, f = c["CAP_ANCHO"], c["CAP_ALTO"], c["CAP_FPS"]
bgr = w * h * 3
print(f"un cuadro {w}×{h} en BGR: {w} × {h} × 3 = {bgr:,} B = {bgr / 1e6:.2f} MB")
print(f"a {f} FPS: {bgr * f / 1e6:.0f} MB/s que la CPU recibe y convierte (BGRx → BGR) si Python quiere el cuadro completo")
r = c["LADO"] * c["LADO"] * 3
print(f"en vic Python recibe {c['LADO']}×{c['LADO']}×3 = {r:,} B por cuadro: {bgr / r:.0f} veces menos")
print(f"el tensor de la red: 1×3×{c['LADO']}×{c['LADO']} float32 = {r * 4:,} B")
EOF
paso "p2 secciones" grep -n "^### " entrada/probar-camara.txt
paso "p2 argus" sh -c "grep -m7 'GST_ARGUS' entrada/probar-camara.txt | cut -c1-140"
paso "p2 fps" sh -c "grep fpsdisplaysink0 entrada/probar-camara.txt | sed 's/.*last-message = //' | tail -3"
paso "p2 modos" cat mundo/imx219.json
py "p2 camara" <<'EOF'
# Tu secciones() y camara() con la captura de muestra y con la variante en que otro proceso tiene la cámara.
import sys; sys.path[:0] = [".", "pipeline"]
from tiempos import camara, secciones
from mundo.comun import VARIANTES, captura, leer_texto
s = secciones(leer_texto(captura("probar-camara")))
print("secciones:", ", ".join(k for k in s if k != "cabecera"))
k = camara(s)
print({x: k[x] for x in ("video", "argus_activo", "foto", "fps_media", "cv2", "cv2_gstreamer", "errores")})
print("modos:", ", ".join(f"{m['ancho']}×{m['alto']}@{m['fps']:g}" for m in k["modos"]))
k = camara(secciones(leer_texto(VARIANTES / "probar-camara-argus.txt")))
print("variante argus:", {x: k[x] for x in ("foto", "fps_media")}, "·", k["errores"][0][:110])
EOF
paso "p2 verificar" python3 verificar.py camara

# paso 3 · la cadena: de la cámara a Python
paso "p3 cadenas" bash mac/contenedor.sh sh -c 'cd /jetson && for p in cpu vic; do echo "--pre $p:"; DOJO_GST= python3 gst.py --imprimir camara $p | sed "s/ ! /\n  ! /g"; done'
paso "p3 probar" bash mac/contenedor.sh python3 /jetson/gst.py --probar
# La cadena sola, sin Python: la misma de camara.py con fpsdisplaysink en lugar del appsink (en el contenedor, en software).
paso "p3 sin-python" bash mac/contenedor.sh sh -c 'cd /jetson && timeout -s INT 6 gst-launch-1.0 -e -v $(python3 gst.py --imprimir camara vic | sed "s/appsink.*/fpsdisplaysink video-sink=fakesink text-overlay=false sync=false/") 2>&1 | grep -o "rendered.*" | tail -3'
py "pc caja" <<'EOF'
# La caja que recorta nvvidconv en --pre vic para dar lo mismo que la receta (lado corto a 256 y el centro de 224).
import sys; sys.path[:0] = [".", "jetson"]
from gst import caja_centro
from mundo.comun import caso
c = caso()
w, h = c["CAP_ANCHO"], c["CAP_ALTO"]
lado = round(min(w, h) * c["LADO"] / c["LADO_RESIZE"])
print(f"lado corto {min(w, h)} → {c['LADO_RESIZE']}: escala {c['LADO_RESIZE'] / min(w, h):.4f}; el centro de {c['LADO']} es {min(w, h)} × {c['LADO']} / {c['LADO_RESIZE']} = {lado} px del original")
l, t, r, b = caja_centro(w, h, c["LADO_RESIZE"], c["LADO"])
print(f"caja: left={l} top={t} right={r} bottom={b} (coordenadas, no márgenes): {r - l} × {b - t} px → {c['LADO']} × {c['LADO']}")
EOF
paso "p3 gst" sh -c "sed -n '/^### gst/,/^### config/p' entrada/correr-camara-cpu.txt | sed '\$d' | sed 's/ ! /\n  ! /g'"
paso "p3 cuadros" sh -c "sed -n '/^### cuadros/,/^### tegrastats/p' entrada/correr-camara-vic.txt | head -6"
py "p3 funciones" <<'EOF'
# Tu cuadros() y percentiles() con las filas de la muestra.
import sys; sys.path[:0] = [".", "pipeline"]
from tiempos import cuadros, percentiles, secciones
from mundo.comun import captura, leer_texto
f = cuadros(secciones(leer_texto(captura("correr-camara-vic")))["cuadros"])
print(len(f), "cuadros · el primero:", f[0])
print("total:", percentiles([x["total_ms"] for x in f]))
print("1 a 100:", percentiles([float(x) for x in range(1, 101)]))
EOF
paso "p3 verificar" python3 verificar.py capturas

# paso 4 · los tiempos: FPS de punta a punta, en qué se va cada ms, y la cola
py "pc presupuesto" <<'EOF'
# Cuánto tiempo hay por cuadro: la meta del caso, el periodo de la cámara y lo que se lleva la red de la estación 2.
import json, sys; sys.path[:0] = ["."]
from mundo.comun import ESTACION2, caso
c, e2 = caso(), json.loads((ESTACION2 / "decision.json").read_text())
print(f"meta: {c['FPS_META']} FPS → {1000 / c['FPS_META']:.1f} ms por cuadro, de punta a punta")
print(f"la cámara: {c['CAP_FPS']} FPS → un cuadro cada {1000 / c['CAP_FPS']:.1f} ms")
print(f"estación 2 ({e2['precision']}{', MUESTRA' if e2.get('muestra') else ''}): pre {e2['ms_pre']} + red {e2['ms_inf']} = {e2['ms_total']} ms → {e2['fps_punta']} FPS")
print(f"a la red le quedan {1000 / c['FPS_META'] - e2['ms_inf']:.1f} ms para leer, preprocesar y decidir; a {c['CAP_FPS']} FPS no alcanza ({1000 / c['CAP_FPS']:.1f} < {e2['ms_inf']})")
print(f"latencia: ≤ {c['LAT_META_MS']} ms de la foto al veredicto")
EOF
paso "p4 resumen" sh -c 'for f in entrada/correr-camara-*.txt; do echo "$f:"; sed -n "/^### resumen/,/^### fin/p" "$f" | sed "1d;\$d"; done'
paso "p4 tegrastats" sh -c "sed -n '/^### tegrastats/{n;p;}' entrada/correr-camara-vic.txt | cut -c1-200"
paso "p4 tiempos" python3 pipeline/tiempos.py
paso "p4 md" cat tiempos.md
py "p4 cola" <<'EOF'
# La variante sin drop: los mismos FPS, la espera en cero, y el veredicto cada vez más tarde.
import sys; sys.path[:0] = [".", "pipeline"]
from tiempos import secciones, tiempos
from mundo.comun import VARIANTES, caso, leer_texto
t = leer_texto(VARIANTES / "correr-camara-cpu-sin-drop.txt")
r = tiempos(secciones(t), caso())
print(t.split("\n### gst\n")[1].split("\n")[0][-60:])
print(f"{r['fps_punta']} FPS · espera p50 {r['partes']['espera']['p50']} ms · RAM pico {r['tegra']['ram_pico_mb']} MB")
print(r["cola"])
EOF
paso "p4 verificar" python3 verificar.py tiempos

# paso 5 · el video de la banda y el veredicto por producto
usa pipeline/veredictos.py
py "pc cuadros-por-producto" <<'EOF'
# Cuántos cuadros ve la red de cada producto, y cuánto tarda el voto.
import sys; sys.path[:0] = ["."]
from mundo.comun import caso
c = caso()
seg, v = c["SEG_PRODUCTO"], c["VOTO_VENTANA"]
for fps in (c["FPS_META"], 18.8, 28.2):
    n = seg * fps
    print(f"a {fps:>4} FPS: {seg} s × {fps} = {n:.0f} cuadros por producto; {v} para votar = {v / fps:.2f} s; en el centro (60 %) caben {0.6 * n:.0f}")
EOF
paso "p5 video" "$A4/.venv/bin/python" mac/hacer-video.py "$A4" entrada/video
paso "p5 guion" sh -c 'ls -l entrada/video; head -6 entrada/video/guion.csv; echo …; grep -c ",no$" entrada/video/guion.csv | sed "s/$/ productos con otra orden/"; cmp entrada/video/guion.csv mundo/muestras/laboratorio/guion.csv && echo "el mismo guion que el de la muestra (determinista)"'
paso "p5 ffprobe" ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,nb_frames -of default=nw=1 entrada/video/banda.mp4
paso "p5 llevar" sh -c "bash mac/llevar.sh --local '$D-dojo' && mkdir -p '$D-dojo/modelo' '$D-dojo/motores' '$D-dojo/falsa' && cp '$A4/modelo/labels.json' '$D-dojo/modelo/' && printf 'FALSO engine de mentira\n' > '$D-dojo/motores/resnet50-fp16.engine' && cp '$SOL/jetson_falsa.py' '$SOL/colores.json' '$D-dojo/falsa/' && echo 'más labels.json y un engine de mentira (la Jetson falsa)'"
paso "p5 contenedor" bash mac/contenedor.sh --dojo "$D-dojo" sh -c \
  'cd /root/dojo/camara && python3 /root/dojo/falsa/jetson_falsa.py . camara.py --fuente video --pre cpu --cada-cuadro --lector tubo | tail -3 && sed -n "/^### cuadros/,/^### tegrastats/p" capturas/correr-video-cpu.txt | sed -n "1,3p;46,50p" && sed -n "/^### resumen/,/^### fin/p" capturas/correr-video-cpu.txt'
paso "p5 muestra" sh -c "grep -E '^[0-9]+,[0-9.]+,1,' entrada/correr-video-cpu.txt | cut -d, -f3,4,10- | head -20"
py "p5 votar" <<'EOF'
# Tu votar() y por_producto(): el mismo video con voto de 5 cuadros y de 1.
import sys; sys.path[:0] = [".", "pipeline"]
from tiempos import cuadros, secciones
from veredictos import leer_guion, por_producto, votar
from mundo.comun import VIDEO, captura, leer_texto
print(votar(["dudoso", "ok", "ok", "no", "ok", "ok", "no", "no"], [1, 1, 1, 1, 2, 2, 2, 2], 3))
_, guion = leer_guion(VIDEO / "guion.csv")
f = cuadros(secciones(leer_texto(captura("correr-video-cpu")))["cuadros"])
for v in (5, 3, 1):
    r = por_producto(f, guion, v)
    print(f"ventana {v}: {r['bien']}/40 bien · falsos ok {r['falsos_ok']} · falsos no {r['falsos_no']} · sin veredicto {r['sin_veredicto']}")
p = next(x for x in por_producto(f, guion, 1)["productos"] if x["salida"] == "ok" and x["esperado"] == "no")
print("con ventana 1, el producto", p)
EOF

# paso 6 · cpu contra vic: el mismo video, dos preprocesados
paso "p6 veredictos" python3 pipeline/veredictos.py
paso "p6 md" cat veredictos.md
py "p6 acuerdo" <<'EOF'
# Tu acuerdo(): cuadro por cuadro, ¿la red vio lo mismo con la receta (cpu) y con el VIC?
import sys; sys.path[:0] = [".", "pipeline"]
from tiempos import cuadros, secciones
from veredictos import acuerdo
from mundo.comun import captura, leer_texto
a, b = (cuadros(secciones(leer_texto(captura(f"correr-video-{p}")))["cuadros"]) for p in ("cpu", "vic"))
r = acuerdo(a, b)
print({k: r[k] for k in ("cuadros", "iguales", "acuerdo")}, "· los primeros distintos:", r["distintos"][:8])
i = r["distintos"][0]
print("cuadro", i, "· cpu:", a[i]["top1"], a[i]["p"], "· vic:", b[i]["top1"], b[i]["p"], "· producto", a[i]["producto"])
EOF
paso "p6 bgr" sh -c 'python3 -c "
import sys; sys.path[:0] = [\".\", \"pipeline\"]
from tiempos import cuadros, secciones
from veredictos import leer_guion, por_producto
from mundo.comun import VARIANTES, VIDEO, leer_texto
_, g = leer_guion(VIDEO / \"guion.csv\")
r = por_producto(cuadros(secciones(leer_texto(VARIANTES / \"correr-video-cpu-bgr.txt\"))[\"cuadros\"]), g, 5)
print(\"BGR sin voltear:\", r[\"bien\"], \"de 40 bien · falsos ok\", r[\"falsos_ok\"], \"· exactitud por cuadro\", r[\"exactitud_cuadros\"])
"'
paso "p6 verificar" python3 verificar.py video

# paso 7 · verla desde la Mac: cuadros, MJPEG y RTP
py "pc ancho-de-banda" <<'EOF'
# Lo que cuesta mirar: JPEG cada tanto (MJPEG) contra H.264 (RTP), por la red de la bodega.
import sys; sys.path[:0] = ["."]
from mundo.comun import caso
c = caso()
kb = 40          # [supuesto] un JPEG de 640 × 360 con calidad 80
print(f"MJPEG: {c['VER_FPS']} FPS × ≈ {kb} KB = {c['VER_FPS'] * kb * 8 / 1000:.2f} Mbit/s")
print(f"H.264 a 8 Mbit/s (grabar.sh y stream.sh): {8 / (c['VER_FPS'] * kb * 8 / 1000):.0f} veces más, a {c['CAP_FPS']} FPS completos")
print(f"crudo: {c['CAP_ANCHO'] * c['CAP_ALTO'] * 1.5 * c['CAP_FPS'] * 8 / 1e6:.0f} Mbit/s en NV12; no cabe en ninguna red de bodega")
EOF
paso "p7 ver" bash mac/contenedor.sh --dojo "$D-dojo" bash -c \
  "cd /root/dojo/camara && (python3 /root/dojo/falsa/jetson_falsa.py . camara.py --fuente camara --pre vic --orden Milk --segundos 6 --lector tubo --ver 8080 --guardar-cada 2 > /tmp/ver.txt 2>&1 &); sleep 3; python3 -c \"
import urllib.request
r = urllib.request.urlopen('http://127.0.0.1:8080/', timeout=5)
print('HTTP', r.status, '·', r.headers['Content-Type'])
d = b''
while d.count(b'--cuadro') < 4:
    trozo = r.read(4096)
    if not trozo:
        break
    d += trozo
print('cuadros JPEG leídos:', d.count(b'--cuadro') - 1)
\"; sleep 5; tail -2 /tmp/ver.txt; ls cuadros/"
paso "p7 sdp" cat mundo/camara.sdp
paso "p7 stream" sh -c 'sed -n "/^set /,\$p" jetson/stream.sh | grep -v "^ *#" | head -12'

# paso 8 · el presupuesto, la decisión y listo
usa pipeline/presupuesto.py
paso "p8 presupuesto" python3 pipeline/presupuesto.py
paso "p8 md" cat presupuesto.md
py "p8 variantes" <<'EOF'
# El mismo presupuesto con una variante en lugar de una captura del laboratorio: qué cambia en la decisión.
import json, sys; sys.path[:0] = [".", "pipeline"]
import presupuesto as pr, tiempos as ti, veredictos as ve
from mundo.comun import CAPTURAS, LABORATORIO, VARIANTES, caso
c = caso()
e2 = json.loads((LABORATORIO / "estacion2" / "decision.json").read_text())
for cambio in ({}, {"correr-camara-cpu": "correr-camara-cpu-sin-drop"}, {"correr-video-cpu": "correr-video-cpu-bgr"}):
    arch = {n: LABORATORIO / f"{n}.txt" for n in CAPTURAS} | {n: VARIANTES / f"{v}.txt" for n, v in cambio.items()}
    t, v = ti.todo(c, arch), ve.todo(c, arch, LABORATORIO / "guion.csv")
    filas = [pr.fila(k, t, v, e2, c) for k, x in t["corridas"].items() if not x["cada_cuadro"]]
    d = pr.decidir(filas, c)
    print(f"{', '.join(cambio.values()) or 'laboratorio'}: elegida {d['elegida']}")
    for k, m in d["descartadas"].items():
        print(f"   {k} fuera: {m[:120]}")
otra = json.loads((VARIANTES / "decision-otro-engine.json").read_text())
t = ti.todo(c, {n: LABORATORIO / f"{n}.txt" for n in CAPTURAS})
v = ve.todo(c, {n: LABORATORIO / f"{n}.txt" for n in CAPTURAS}, LABORATORIO / "guion.csv")
print("con la decisión de otro engine:", pr.fila("camara-vic", t, v, otra, c)["motivos"])
EOF
paso "p8 decision" cat decision.json
paso "p8 huellas" sh -c 'shasum -a 256 tiempos.json veredictos.json presupuesto.json entrada/estacion2/decision.json | cut -c1-16,65-; python3 -c "import json; print(json.dumps(json.load(open(\"presupuesto.json\"))[\"huellas\"], indent=1))" | cut -c1-50'
paso "final verificar" python3 verificar.py
rm -rf "$D-dojo"
