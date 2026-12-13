#!/usr/bin/env bash
# Prueba los scripts de jetson/ en un Ubuntu 18.04 de ARM (Python 3.6.9 y GStreamer 1.14.5, los de JetPack 4.6) con Docker,
# en esta Mac, de punta a punta sobre un video real de la banda:
#   1. mac/hacer-video.py (con el venv de la estación 4 y ffmpeg) hace banda.mp4 y guion.csv;
#   2. mac/llevar.sh --local arma la carpeta ~/dojo de la Jetson (más labels.json de la estación 4 y un engine de mentira);
#   3. en el contenedor (mac/contenedor.sh: GStreamer en SOFTWARE con DOJO_GST=software, el python3-opencv 3.2 de Ubuntu
#      18.04, SIN GStreamer, y la Jetson falsa de jetson_falsa.py: TensorRT y CUDA de mentira) corren preparar.sh,
#      probar-camara.sh, gst.py, camara.py (video cpu y vic cada cuadro, cámara de prueba con --ver, Ctrl+C, video en tiempo
#      real) y se compila todo con Python 3.6;
#   4. mac/traer.sh --local trae las capturas a una copia del kit y la solución (pipeline/) las lee.
# Prueba que corran en 3.6 y la forma de lo que escriben; NO mide nada de la Jetson: los ms son de la Mac en un contenedor
# de ARM, y la exactitud es la de la Jetson falsa (colores), no la del modelo.
#   bash probar-jetson.sh <carpeta-vacía> <carpeta de la estación 4>      # ≈ 2 min (+ ≈ 1.5 min la primera vez: la imagen)
# Deja todo en <carpeta>.log (secciones «### nombre»). Si docker pull se queda colgado:
#   DOCKER_CONFIG=<carpeta con un config.json que diga {}> bash probar-jetson.sh …
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$(cd "$SOL/../borde-camara" && pwd)"
D="${1:?uso: bash probar-jetson.sh <carpeta-vacía> <carpeta de la estación 4>}"; LOG="$D.log"
A4="$(cd "${2:?uso: bash probar-jetson.sh <carpeta-vacía> <carpeta de la estación 4>}" && pwd)"
rm -rf "$D"; mkdir -p "$D"; D="$(cd "$D" && pwd)"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
CONT() { bash "$D/kit/mac/contenedor.sh" --dojo "$D/dojo" bash -c "$1"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline -cf - .) | (mkdir -p "$D/kit" && cd "$D/kit" && tar -xf -)
cp -R "$SOL/pipeline" "$D/kit/pipeline"
cd "$D/kit" || exit 1

paso "video" "$A4/.venv/bin/python" mac/hacer-video.py "$A4" entrada/video
paso "ffprobe" sh -c 'ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,nb_read_frames -of default=nw=1 entrada/video/banda.mp4; ls -l entrada/video; head -3 entrada/video/guion.csv'
paso "llevar" bash mac/llevar.sh --local "$D/dojo"
mkdir -p "$D/dojo/modelo" "$D/dojo/motores" "$D/dojo/falsa"
cp "$A4/modelo/labels.json" "$D/dojo/modelo/"
printf 'FALSO engine de mentira\n' > "$D/dojo/motores/resnet50-fp16.engine"
cp "$SOL/jetson_falsa.py" "$SOL/colores.json" "$D/dojo/falsa/"
paso "viaja" sh -c "cd '$D/dojo' && find . -type f | sort && du -sh camara | cut -f1"

F="python3 /root/dojo/falsa/jetson_falsa.py /root/dojo/camara camara.py"
paso "py36 versiones" CONT 'python3 --version; uname -m; python3 -c "import numpy, PIL, cv2, re; print(\"numpy\", numpy.__version__, \"· Pillow\", PIL.__version__, \"· cv2\", cv2.__version__, \"·\", re.search(r\"GStreamer:\s*(\S+)\", cv2.getBuildInformation()).group(0))"; gst-launch-1.0 --version | head -2'
paso "py36 compila" CONT 'cd /root/dojo/camara && for f in *.py; do python3 -c "import sys; compile(open(sys.argv[1], encoding=\"utf-8\").read(), sys.argv[1], \"exec\")" "$f" && echo "$f: compila en 3.6"; done; for f in *.sh; do bash -n "$f" && echo "$f: sintaxis ok"; done'
paso "preparar" CONT 'cd /root/dojo/camara && bash preparar.sh; echo "rc $?"'
paso "gst probar" CONT 'cd /root/dojo/camara && python3 gst.py --probar'
paso "gst cadenas jetson" CONT 'cd /root/dojo/camara && for p in cpu vic; do DOJO_GST= python3 gst.py --imprimir camara $p; echo; done; DOJO_GST= python3 gst.py --imprimir video vic --video /root/dojo/camara/video/banda.mp4 --cada-cuadro'
paso "gst cadenas software" CONT 'cd /root/dojo/camara && python3 gst.py --imprimir camara vic; echo; python3 gst.py --imprimir camara vic --lector tubo'
paso "probar-camara" CONT 'cd /root/dojo/camara && timeout 120 bash probar-camara.sh; echo "rc $?"; grep -n "^### \|^codigo\|^foto\|^activo" capturas/probar-camara.txt'
paso "info" CONT "cd /root/dojo/camara && $F --info"
paso "opencv alto" CONT "cd /root/dojo/camara && $F --fuente video --pre cpu --cada-cuadro --salida /tmp/alto.txt; echo \"rc \$?\"; sed -n '/^### alto/,\$p' /tmp/alto.txt"
paso "video cpu" CONT "cd /root/dojo/camara && $F --fuente video --pre cpu --cada-cuadro --lector tubo | tail -4; sed -n '/^### resumen/,\$p' capturas/correr-video-cpu.txt"
paso "video vic" CONT "cd /root/dojo/camara && $F --fuente video --pre vic --cada-cuadro --lector tubo | tail -4; sed -n '/^### resumen/,\$p' capturas/correr-video-vic.txt"
paso "camara cpu" CONT "cd /root/dojo/camara && $F --fuente camara --pre cpu --orden Milk --segundos 6 --lector tubo | tail -3; sed -n '/^### gst/,/^### config/p;/^### resumen/,\$p' capturas/correr-camara-cpu.txt"
paso "camara vic ver" CONT "cd /root/dojo/camara && ($F --fuente camara --pre vic --orden Milk --segundos 6 --lector tubo --ver 8080 --guardar-cada 2 > /tmp/ver.txt 2>&1 &) ; sleep 3; python3 - <<'PY'
import urllib.request
r = urllib.request.urlopen('http://127.0.0.1:8080/', timeout=5)
print('HTTP', r.status, '·', r.headers['Content-Type'])
datos = b''
while datos.count(b'--cuadro') < 4:
    trozo = r.read(4096)
    if not trozo:
        break
    datos += trozo
print('cuadros leídos:', datos.count(b'--cuadro') - 1, '· empieza con JPEG:', b'\xff\xd8' in datos)
PY
sleep 5; tail -3 /tmp/ver.txt; ls cuadros/; sed -n '/^### resumen/,\$p' capturas/correr-camara-vic.txt"
paso "ctrl-c" CONT "cd /root/dojo/camara && timeout -s INT 4 $F --fuente camara --pre cpu --orden Milk --segundos 60 --lector tubo --salida /tmp/int.txt | tail -2; echo \"rc \$?\"; grep -E '^(cuadros|interrumpido)' /tmp/int.txt; echo \"gst-launch vivos: \$(pgrep -c -x gst-launch-1.0)\""
paso "video tiempo real" CONT "cd /root/dojo/camara && $F --fuente video --pre vic --segundos 4 --lector tubo --salida /tmp/real.txt | tail -1; sed -n '/^### gst/{n;p;}' /tmp/real.txt; grep -E '^(cuadros|segundos|fps_punta)' /tmp/real.txt"
paso "grabar y stream" CONT 'cd /root/dojo/camara && bash stream.sh; echo "rc $?"; bash grabar.sh 2>&1 | tail -3; echo "rc $?"'
paso "traer" bash mac/traer.sh --local "$D/dojo"
paso "solucion tiempos" sh -c "ls entrada/ && python3 pipeline/tiempos.py && sed -n '/^| Corrida/,/^\$/p' tiempos.md"
paso "solucion veredictos" sh -c "python3 pipeline/veredictos.py; sed -n '/^| Corrida/,\$p' veredictos.md | head -8"
echo "listo: $LOG"
