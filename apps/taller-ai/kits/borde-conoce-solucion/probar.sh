#!/usr/bin/env bash
# Corre el Guiado de la estación 1 de «IA en el borde» en una carpeta limpia, como lo haría una persona, con los archivos
# de esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar y, en entrada/, las MUESTRAS del laboratorio. Incluye los comandos de los precálculos («pc …»).
# Uso: bash probar.sh <carpeta-vacía>    (≈ 1 min la primera vez, por la imagen python:3.6-slim; Python 3.10+ y Docker)
# Lo que solo pasa en la Jetson (y lo que la Mac le pide por SSH o por la consola serie) no se corre aquí: queda pendiente
# en la página, con «donde: jetson» y sin salida. Nada de lo que sale de la Jetson se inventa.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../borde-conoce"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline \
  --exclude ./jetson.json --exclude ./jetson.md --exclude ./carga.json --exclude ./carga.md \
  --exclude ./revision.json --exclude ./revision.md -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" python3 --version
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts entrada
paso "p0 esqueleto" python3 verificar.py identifica ficha tegra revisar listo

# paso 1 · los scripts: en qué máquina corre cada uno, y los de la Jetson en Python 3.6
paso "p1 file" sh -c 'file jetson/* mac/* | sed "s/, with very long lines ([0-9]*)//"'
paso "p1 bash" sh -c 'for f in jetson/*.sh mac/*.sh; do bash -n "$f" && echo "$f: sintaxis ok"; done'
paso "p1 py36" docker run --rm -v "$PWD/jetson:/jetson:ro" python:3.6-slim sh -c \
  'python3 --version; uname -m; for f in /jetson/*.py; do python3 -c "import sys; compile(open(sys.argv[1]).read(), sys.argv[1], \"exec\")" "$f" && echo "$f: compila en 3.6"; done'
paso "p1 ayuda" docker run --rm -v "$PWD/jetson:/jetson:ro" python:3.6-slim sh -c \
  'python3 /jetson/leer-jetson.py --help; echo; python3 /jetson/carga.py --help'
paso "p1 contenedor" docker run --rm -v "$PWD/jetson:/jetson:ro" python:3.6-slim sh -c \
  'python3 /jetson/leer-jetson.py --salida /tmp/c.txt > /dev/null; grep -c . /tmp/c.txt; sed -n "s/^### //p" /tmp/c.txt | tr "\n" " "; echo; sed -n "/^### energia/,/^### camaras/p" /tmp/c.txt | sed -n 2p'
paso "p1 conf" grep -v "^#" jetson/sshd-dojo.conf
paso "p1 verificar" python3 verificar.py scripts

# paso 2 · identificar: lo que se ve en la caja y la primera línea de nv_tegra_release
usa pipeline/ficha.py
paso "p2 a-mano" cat entrada/a-mano.json
paso "p2 release" sh -c 'for f in mundo/muestras/jetson/*.txt; do printf "%-24s %s\n" "$(basename "$f" .txt)" "$(sed -n "/^### nv_tegra_release/{n;p;}" "$f" | cut -c1-60)"; done'
py "p2 versiones" <<'EOF'
# Para cada captura de muestra: la L4T leída, su JetPack, TensorRT y si hay que grabar la microSD.
import sys; sys.path[:0] = ["."]
from pipeline import ficha as fi
from mundo.comun import MUESTRAS, caso, catalogo, leer_texto
c, cat = caso(), catalogo()
for p in sorted((MUESTRAS / "jetson").glob("*.txt")):
    s = fi.secciones(leer_texto(p))
    try:
        v = fi.l4t(s)
        j = fi.jetpack(v, cat)
        print(f"{p.stem:<24} L4T {'.'.join(map(str, v)):<7} → JetPack {j['jetpack'] or '¿?':<6} TensorRT {j['tensorrt'] or '¿?':<6} "
              f"{'GRABAR' if fi.grabar(v, c) else 'ya está'}")
    except ValueError as e:
        print(f"{p.stem:<24} ValueError: {str(e)[:70]}…")
EOF
py "pc jetpack" <<'EOF'
# Comparar versiones como texto engaña: «32.10» < «32.7» letra por letra. Como números (tuplas), no.
pares = [("32.7.1", "32.7"), ("32.5.0", "32.7"), ("32.10.0", "32.7"), ("36.4.3", "32.7")]
for v, m in pares:
    t = tuple(int(x) for x in v.split(".")); tm = tuple(int(x) for x in m.split("."))
    print(f"{v:>8} ≥ {m}?  como texto: {str(v >= m):<5}  como números: {t[:len(tm)] >= tm}")
EOF
paso "p2 verificar" python3 verificar.py identifica

# paso 3 · grabar la microSD (en la Mac; la microSD de verdad no se toca aquí)
py "pc sd" <<'EOF'
# dd escribe la imagen DEScomprimida. El zip pesa 6,561,246,401 bytes y trae adentro sd-blob-b01.img, de 13,816,037,376
# (el índice del zip en el servidor de NVIDIA, leído el 2026-12-13; en el paso 3, unzip -l y grabar-sd.sh lo dicen).
zip_gb, img_gb = 6_561_246_401 / 1e9, 13_816_037_376 / 1e9
print(f"el zip: {zip_gb:.2f} GB · se baja una vez · adentro, la imagen: {img_gb:.2f} GB")
for mbs in (20, 40, 80):                  # supuesto: lo que escribe una microSD A1/U3 en un lector USB 3
    print(f"  {img_gb:.2f} GB a {mbs} MB/s → {img_gb * 1000 / mbs / 60:4.1f} min")
EOF
paso "p3 sin-zip" bash mac/grabar-sd.sh
# Los discos de la Mac donde se prueba el kit no se publican: sin-discos.awk cambia esa lista por una nota.
cat > .taller/sin-discos.awk <<'AWK'
/^== 2\./ { print; print "(aquí diskutil lista los discos externos de tu Mac; los de la Mac de prueba se omiten)"; s = 1; next }
s && ($0 ~ /^\/dev\/disk/ || $0 ~ /^ +(#|[0-9]+):/ || $0 ~ /^$/) { next }
{ s = 0; print }
AWK
paso "p3 demo" bash -c 'set -o pipefail; cd .taller && printf "no es una imagen\n" > demo.img && zip -q demo.zip demo.img && cd .. && bash mac/grabar-sd.sh .taller/demo.zip | sed "s/^sha256 .*/sha256 (la del zip de prueba)/" | awk -f .taller/sin-discos.awk'
paso "p3 guarda" bash -c 'set -o pipefail; bash mac/grabar-sd.sh .taller/demo.zip disk0 2>&1 | sed "s/^sha256 .*/sha256 (la del zip de prueba)/" | awk -f .taller/sin-discos.awk'
paso "p3 corrupto" sh -c 'cp .taller/demo.zip .taller/roto.zip && printf "XXXX" | dd of=.taller/roto.zip bs=1 seek=40 conv=notrunc 2>/dev/null && bash mac/grabar-sd.sh .taller/roto.zip'

# paso 4 · la primera vez: consola serie (en la Mac, con la Jetson por micro-USB)
paso "p4 puertos" sh -c 'ls /dev/cu.usbmodem* 2>&1 || true'
paso "p4 consola" bash mac/consola-serie.sh

# paso 5 · tu usuario y tu llave (la llave en la Mac; usuario.sh en la Jetson)
paso "p5 llave" sh -c 'ssh-keygen -q -t ed25519 -N "" -f .taller/jetson-dojo -C "mac a jetson-dojo" && ls -l .taller/jetson-dojo* | awk "{print \$1, \$NF}" && head -c 80 .taller/jetson-dojo.pub && echo "…" && ssh-keygen -l -f .taller/jetson-dojo.pub | sed "s/SHA256:[^ ]*/SHA256:(su huella)/"'
paso "p5 config" sh -c 'cat <<CONF
Host jetson-dojo
  HostName 192.168.1.60
  User dojo
  IdentityFile ~/.ssh/jetson-dojo
  IdentitiesOnly yes
CONF
printf "Host jetson-dojo\n  HostName 192.168.1.60\n  User dojo\n  IdentityFile ~/.ssh/jetson-dojo\n  IdentitiesOnly yes\n" > .taller/ssh_config; ssh -G -F .taller/ssh_config jetson-dojo 2>/dev/null | grep -E "^(hostname|user|port|identityfile|identitiesonly) "'
paso "p5 guardas" grep -n "exit 1" jetson/usuario.sh
paso "p5 mac" cat entrada/mac-ssh.txt

# paso 6 · sin escritorio, y la ficha
py "pc memoria" <<'EOF'
# El escritorio (GNOME) se come memoria que comparten CPU y GPU. Las dos capturas del laboratorio: con él y sin él.
import sys; sys.path[:0] = ["."]
from pipeline import ficha as fi
from mundo.comun import MUESTRAS, caso, leer_texto
c = caso()
con = fi.memoria(fi.secciones(leer_texto(MUESTRAS / "jetson/laboratorio-escritorio.txt")))
sin = fi.memoria(fi.secciones(leer_texto(MUESTRAS / "jetson/laboratorio-lista.txt")))
print(f"total {sin['total_mb']:,} MiB · con escritorio {con['disponible_mb']:,} disponibles · sin él {sin['disponible_mb']:,}")
print(f"el escritorio cuesta {sin['disponible_mb'] - con['disponible_mb']:,} MiB = {100 * (sin['disponible_mb'] - con['disponible_mb']) / sin['total_mb']:.0f} % de la memoria")
print(f"el kit pide {c['MEM_DISPONIBLE_MIN_MB']:,}: con escritorio {'alcanza' if con['disponible_mb'] >= c['MEM_DISPONIBLE_MIN_MB'] else 'NO alcanza'}, sin él {'alcanza' if sin['disponible_mb'] >= c['MEM_DISPONIBLE_MIN_MB'] else 'no alcanza'}")
EOF
paso "p6 secciones" grep -n "^### " entrada/jetson-crudo.txt
paso "p6 arranque" sh -c 'for f in entrada/antes-crudo.txt entrada/jetson-crudo.txt; do echo "$f: $(sed -n "/^### arranque/,/^### usuarios/p" "$f" | sed "1d;\$d" | tr "\n" " ")"; done'
paso "p6 swap" sh -c "sed -n '/^### swap/,/^### disco/p' entrada/jetson-crudo.txt | sed '1d;\$d'"
paso "p6 ficha" python3 pipeline/ficha.py
paso "p6 json" python3 -c "import json; f = json.load(open('jetson.json')); print(json.dumps({k: f[k] for k in ('software', 'memoria')}, indent=1, ensure_ascii=False))"
paso "p6 verificar" python3 verificar.py ficha

# paso 7 · la energía: nvpmodel, tegrastats y 5 minutos de carga
usa pipeline/tegra.py
py "pc fuente" <<'EOF'
# P = V × I. Lo que puede dar cada fuente de la Nano (guía de NVIDIA) contra lo que pide el modo MAXN.
for n, v, a in (("micro-USB", 5, 2), ("barril J25", 5, 4)):
    print(f"{n:<11} {v} V × {a} A = {v * a:>2} W")
print("modo MAXN: 10 W para el módulo; la tarjeta, la cámara, el USB y el ventilador van aparte")
print(f"caída permitida: 5,000 mV − 5 % = {5000 * 0.95:,.0f} mV (VOLTAJE_MIN_MV)")
EOF
py "pc carga" <<'EOF'
# Cuánto dura carga.py y cuántas líneas deja tegrastats (una por segundo).
import sys; sys.path[:0] = ["."]
from mundo.comun import caso
c = caso()
total = 30 + c["CARGA_MIN"] * 60 + 60
print(f"30 s de reposo + {c['CARGA_MIN']} min de carga + 60 s de enfriar = {total} s = {total / 60:.1f} min")
print(f"tegrastats --interval 1000 → {total} líneas · el voltaje, otras {total}")
EOF
paso "p7 linea" sh -c "sed -n '/^### tegrastats/,/^### voltaje/p' entrada/carga-crudo.txt | sed -n '40p'"
paso "p7 micro-usb" python3 pipeline/tegra.py --muestra micro-usb
py "p7 corta" <<'EOF'
import sys; sys.path[:0] = ["."]
from pipeline import ficha as fi, tegra as tg
from mundo.comun import MUESTRAS, caso, leer_texto
try:
    tg.resumen(fi.secciones(leer_texto(MUESTRAS / "carga/corta.txt")), caso())
except ValueError as e:
    print("ValueError:", e)
EOF
paso "p7 tegra" python3 pipeline/tegra.py
paso "p7 verificar" python3 verificar.py tegra

# paso 8 · la revisión: todo junto
usa pipeline/revisar.py
paso "p8 jetbot" sh -c 'python3 pipeline/revisar.py --muestra jetbot-jp45 | grep -E "^# |✗|!"'
paso "p8 en-conf-d" sh -c 'python3 pipeline/revisar.py --muestra en-conf-d | grep -E "^# |✗"'
paso "p8 a02" sh -c 'python3 pipeline/revisar.py --muestra a02-5w | grep -E "^# |✗|!"'
py "p8 mac" <<'EOF'
# Las tres pruebas desde la Mac de muestra: solo cambian los criterios ssh-mac, solo-llave y root.
import json, sys; sys.path[:0] = ["."]
from pipeline import ficha as fi, revisar as rv
from mundo.comun import MUESTRAS, caso, leer_texto
c = caso()
f = json.load(open("jetson.json")); k = json.load(open("carga.json"))
for n in ("laboratorio-lista", "con-contrasena", "llave-mala"):
    r = rv.revisar(f, k, fi.secciones(leer_texto(MUESTRAS / "mac" / f"{n}.txt")), c, {})
    print(n, "→", " · ".join(f"{x['id']} {x['estado']}" for x in r["criterios"] if x["id"] in rv.IDS_MAC))
EOF
paso "p8 revisar" python3 pipeline/revisar.py
paso "p8 verificar" python3 verificar.py revisar

# paso 9 · listo: todo de la misma entrada
paso "p9 huellas" sh -c 'shasum -a 256 entrada/jetson-crudo.txt jetson.json carga.json | cut -c1-16,65-; python3 -c "import json; print(json.dumps(json.load(open(\"revision.json\"))[\"huellas\"], indent=1))" | cut -c1-40'
paso "final verificar" python3 verificar.py
