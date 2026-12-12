#!/usr/bin/env bash
# Las 6 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X,
# el síntoma con verificar.py, la confirmación, el arreglo (como lo haría la persona) y romper --verificar. Deja cada
# salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 15 s)
set -uo pipefail
D="$1"; LOG="$D-fallas.log"
: > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
caso() { sed -i '' "s/^$1=.*/$1=$2/" caso.env; }

paso "antes" python3 verificar.py

# 1 · crlf: instalar.sh guardado con saltos de línea de Windows
paso "crlf romper" python3 romper.py --mostrar --falla crlf
paso "crlf sintoma" python3 verificar.py scripts
paso "crlf confirma" sh -c 'file wsl/instalar.sh; LC_ALL=C grep -c $'"'"'\r'"'"' wsl/instalar.sh; head -1 wsl/instalar.sh | xxd | head -2'
paso "crlf bash" sh -c "printf 'set -euo pipefail\r\necho hola\r\n' > .taller/demo.sh; bash .taller/demo.sh 2>&1 | cat -v"
paso "crlf arreglo" sh -c "sed -i '' 's/\r\$//' wsl/instalar.sh && file wsl/instalar.sh"
paso "crlf verificar" python3 romper.py --verificar

# 2 · puerto-22: PUERTO_SSH=22 en caso.env
paso "puerto-22 romper" python3 romper.py --mostrar --falla puerto-22
paso "puerto-22 sintoma" python3 verificar.py scripts receta
paso "puerto-22 confirma" sh -c 'grep -n "^PUERTO_SSH" caso.env; grep -n "^Port" wsl/sshd-dojo.conf; python3 pipeline/receta.py --muestra laboratorio-rtx2060 | grep -E "preparar-windows|^  Port"'
caso PUERTO_SSH 2222
paso "puerto-22 arreglo" sh -c 'grep -n "^PUERTO_SSH" caso.env; python3 pipeline/receta.py | tail -1; python3 pipeline/revisar.py | tail -1'
paso "puerto-22 verificar" python3 romper.py --verificar

# 3 · contrasena: el sshd acepta contraseñas
paso "contrasena romper" python3 romper.py --mostrar --falla contrasena
paso "contrasena sintoma" python3 verificar.py scripts
paso "contrasena confirma" grep -n "Authentication" wsl/sshd-dojo.conf
paso "contrasena arreglo" sh -c "sed -i '' 's/^PasswordAuthentication yes\$/PasswordAuthentication no/; s/^KbdInteractiveAuthentication yes\$/KbdInteractiveAuthentication no/' wsl/sshd-dojo.conf && grep -n 'Authentication' wsl/sshd-dojo.conf"
paso "contrasena verificar" python3 romper.py --verificar

# 4 · idle: INSTANCE_IDLE_MS=15000 (la omisión de WSL)
paso "idle romper" python3 romper.py --mostrar --falla idle
paso "idle sintoma" python3 verificar.py wslconfig
paso "idle confirma" sh -c 'grep -n "^INSTANCE_IDLE_MS" caso.env; python3 pipeline/receta.py --muestra laboratorio-rtx2060 | sed -n "/^\`\`\`ini/,/^\`\`\`$/p"; python3 pipeline/revisar.py --muestra se-apaga | grep "sigue-prendida"'
caso INSTANCE_IDLE_MS -1
paso "idle arreglo" sh -c 'python3 pipeline/receta.py | tail -1; cat receta/wslconfig; python3 pipeline/revisar.py | tail -1'
paso "idle verificar" python3 romper.py --verificar

# 5 · entorno-viejo: una captura nueva y entorno.json de la anterior
paso "entorno-viejo romper" python3 romper.py --mostrar --falla entorno-viejo
paso "entorno-viejo sintoma" python3 verificar.py listo
paso "entorno-viejo confirma" sh -c 'ls entrada/ entrada/anteriores/; head -1 entrada/entorno-crudo.txt | cut -c1-80; shasum -a 256 entrada/entorno-crudo.txt | cut -c1-16; python3 -c "import json; e = json.load(open(\"entorno.json\")); print(\"entorno.json:\", e[\"huellas\"][\"entorno\"][:16], \"·\", \"lista\" if e[\"lista\"] else e[\"faltan\"])"'
paso "entorno-viejo arreglo" sh -c 'python3 pipeline/revisar.py | grep -E "^# |✗"'
paso "entorno-viejo verificar" python3 romper.py --verificar
paso "entorno-viejo despues" sh -c 'mv entrada/anteriores/entorno-crudo-*.txt entrada/entorno-crudo.txt && rmdir entrada/anteriores && python3 pipeline/revisar.py | tail -1'

# 6 · fuente-wsl: FUENTE_CALOR=wsl
paso "fuente-wsl romper" python3 romper.py --mostrar --falla fuente-wsl
paso "fuente-wsl sintoma" python3 verificar.py calor
paso "fuente-wsl confirma" sh -c 'grep -n "^FUENTE_CALOR" caso.env; for t in windows wsl; do echo "$t: $(sed -n "/^### $t\$/,/^### /p" entrada/calor-crudo.txt | sed -n 40p | cut -d, -f6)"; done'
caso FUENTE_CALOR windows
paso "fuente-wsl arreglo" sh -c 'python3 pipeline/calor.py | tail -1'
paso "fuente-wsl verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
