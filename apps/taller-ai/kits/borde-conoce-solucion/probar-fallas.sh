#!/usr/bin/env bash
# Las 6 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X,
# el síntoma con verificar.py, la confirmación, el arreglo (como lo haría la persona) y romper --verificar. Deja cada
# salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 20 s; Docker con python:3.6-slim, como probar.sh)
set -uo pipefail
D="$1"; LOG="$D-fallas.log"
: > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
caso() { sed -i '' "s/^$1=.*/$1=$2/" caso.env; }

paso "antes" python3 verificar.py

# 1 · capture-output: leer-jetson.py «modernizado» con palabras clave de Python 3.7
paso "capture-output romper" python3 romper.py --mostrar --falla capture-output
paso "capture-output sintoma" python3 verificar.py scripts
paso "capture-output confirma" docker run --rm -v "$PWD/jetson:/jetson:ro" python:3.6-slim sh -c \
  'python3 /jetson/leer-jetson.py --salida /tmp/c.txt 2>&1 | tail -4'
paso "capture-output arreglo" sh -c "sed -i '' 's/p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)/p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=60)/; s/return (p.stdout + p.stderr).rstrip/return p.stdout.rstrip/' jetson/leer-jetson.py && grep -n 'subprocess.run\|return p.stdout' jetson/leer-jetson.py"
paso "capture-output docker" docker run --rm -v "$PWD/jetson:/jetson:ro" python:3.6-slim sh -c \
  'python3 /jetson/leer-jetson.py --salida /tmp/c.txt'
paso "capture-output verificar" python3 romper.py --verificar

# 2 · contrasena: el sshd vuelve a aceptar contraseñas
paso "contrasena romper" python3 romper.py --mostrar --falla contrasena
paso "contrasena sintoma" python3 verificar.py scripts
paso "contrasena confirma" grep -n "Authentication" jetson/sshd-dojo.conf
paso "contrasena arreglo" sh -c "sed -i '' 's/^PasswordAuthentication yes\$/PasswordAuthentication no/' jetson/sshd-dojo.conf && grep -n 'Authentication' jetson/sshd-dojo.conf"
paso "contrasena verificar" python3 romper.py --verificar

# 3 · jetpack-viejo: L4T_MIN=32.5 en caso.env
paso "jetpack-viejo romper" python3 romper.py --mostrar --falla jetpack-viejo
paso "jetpack-viejo sintoma" python3 verificar.py identifica
paso "jetpack-viejo confirma" sh -c 'grep -n "^L4T_MIN" caso.env; python3 pipeline/ficha.py --muestra jetbot-jp45 | grep -E "Software|Grabar"'
caso L4T_MIN 32.7
paso "jetpack-viejo arreglo" sh -c 'grep -n "^L4T_MIN" caso.env; python3 pipeline/ficha.py --muestra jetbot-jp45 | grep -E "Grabar"'
paso "jetpack-viejo verificar" python3 romper.py --verificar

# 4 · riel-orin: RIEL_ENTRADA=VDD_IN en caso.env
paso "riel-orin romper" python3 romper.py --mostrar --falla riel-orin
paso "riel-orin sintoma" python3 verificar.py tegra
paso "riel-orin confirma" sh -c 'grep -n "^RIEL_ENTRADA" caso.env; sed -n "/^### tegrastats/{n;p;}" entrada/carga-crudo.txt | grep -oE "(POM_|VDD_)[A-Z0-9_]+ [0-9]+/[0-9]+"'
caso RIEL_ENTRADA POM_5V_IN
paso "riel-orin arreglo" sh -c 'python3 pipeline/tegra.py | grep -E "Veredicto|Entrada"'
paso "riel-orin verificar" python3 romper.py --verificar

# 5 · fabrica: una captura nueva con jetbot/jetbot, y jetson.json de la anterior
paso "fabrica romper" python3 romper.py --mostrar --falla fabrica
paso "fabrica sintoma" python3 verificar.py ficha listo
paso "fabrica confirma" sh -c 'ls entrada/ entrada/anteriores/; sed -n "/^### usuarios/,/^### sshd/p" entrada/jetson-crudo.txt | sed "1d;\$d" | cut -c1-60; shasum -a 256 entrada/jetson-crudo.txt | cut -c1-16; python3 -c "import json; print(\"jetson.json:\", json.load(open(\"jetson.json\"))[\"huellas\"][\"jetson\"][:16])"'
paso "fabrica arreglo" sh -c 'python3 pipeline/ficha.py > /dev/null && python3 pipeline/revisar.py | grep -E "^# |✗"'
paso "fabrica verificar" python3 romper.py --verificar
paso "fabrica despues" sh -c 'mv entrada/anteriores/jetson-crudo-*.txt entrada/jetson-crudo.txt && rmdir entrada/anteriores && python3 pipeline/ficha.py > /dev/null && python3 pipeline/revisar.py | tail -1'

# 6 · sin-guarda: grabar-sd.sh sin la línea que rechaza el disco de tu Mac
paso "sin-guarda romper" python3 romper.py --mostrar --falla sin-guarda
paso "sin-guarda sintoma" python3 verificar.py scripts
paso "sin-guarda confirma" sh -c 'grep -n "disk0\|ARRANQUE" mac/grabar-sd.sh || true; diskutil info / | grep "Part of Whole"'
paso "sin-guarda arreglo" python3 - <<'EOF'
from pathlib import Path
p = Path("mac/grabar-sd.sh")
s = p.read_text()
ancla = "ARRANQUE=\"$(diskutil info / | sed -n 's/.*Part of Whole: *//p')\"\n"
guarda = '[ "$DISCO" != "disk0" ] && [ "$DISCO" != "$ARRANQUE" ] || { echo "✗ $DISCO es el disco de tu Mac: no grabo ahí."; exit 1; }\n'
p.write_text(s.replace(ancla, ancla + guarda, 1))
print("\n".join(l for l in p.read_text().splitlines() if "ARRANQUE" in l))
EOF
paso "sin-guarda verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
