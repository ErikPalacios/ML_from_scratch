#!/usr/bin/env bash
# Corre el Guiado de la estación 2 de «Tu GPU en casa» en una carpeta limpia, como lo haría una persona, con los archivos
# de esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar y, en entrada/, las MUESTRAS del laboratorio. Incluye los comandos de los precálculos («pc …»).
# Uso: bash probar.sh <carpeta-vacía>    (≈ 20 s; solo Python 3.10+, sin paquetes)
# Lo que solo pasa en la laptop (PowerShell, la terminal de Ubuntu, y lo que la Mac le pide por SSH) no se corre aquí: queda
# pendiente en la página, con «donde: propia» y sin salida. Nada de lo que sale de la laptop se inventa.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../gpu-casa-entorno"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline --exclude ./receta \
  --exclude ./entorno.json --exclude ./entorno.md --exclude ./calor.json --exclude ./calor.md -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" python3 --version
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts entrada
paso "p0 esqueleto" python3 verificar.py wslconfig receta revisar calor listo

# paso 1 · los scripts de la laptop: qué hace cada uno y en qué máquina
paso "p1 file" sh -c 'file wsl/*.sh wsl/*.conf mac/*.sh windows/*.ps1 | sed "s/, with very long lines ([0-9]*)//"'
paso "p1 bash" sh -c 'for f in wsl/*.sh mac/*.sh; do bash -n "$f" && echo "$f: sintaxis ok"; done'
paso "p1 conf" grep -v "^#" wsl/sshd-dojo.conf
paso "p1 param" sed -n '/^param(/,/^)/p' windows/preparar-windows.ps1
paso "p1 versiones" grep -n "^DOCKER_VERSION\|^NVIDIA_CONTAINER_TOOLKIT_VERSION" wsl/instalar.sh
paso "p1 secciones" python3 -c "import re; print(' · '.join(m.strip('\"') for m in re.findall(r'^\s*seccion (\"[^\"]+\"|\S+)', open('wsl/revisar-entorno.sh').read(), re.M)))"
paso "p1 verificar" python3 verificar.py scripts

# paso 2 · la red y el .wslconfig
usa pipeline/receta.py
py "p2 builds" <<'EOF'
# El build de cada ficha de muestra decide la red: mirrored desde 22621, NAT desde 19044, y antes no hay GPU en WSL.
import json, sys; sys.path[:0] = ["pipeline", "."]
import receta as rc
from mundo.comun import MUESTRAS, caso
c = caso()
for p in sorted((MUESTRAS / "fichas").glob("*.json")):
    f = json.loads(p.read_text())
    try:
        r = rc.red(f, c)
    except ValueError as e:
        r = f"ValueError: {str(e)[:60]}…"
    print(f"{p.stem:<28} build {f['windows']['build']:>5} · {f['windows']['version']:<5} → {r}")
EOF
py "pc ram" <<'EOF'
# WSL2 toma por omisión la mitad de la RAM de Windows; si no llega a RAM_WSL_MIN_GB, el .wslconfig le da todo menos RAM_WINDOWS_GB.
import json, sys; sys.path[:0] = ["pipeline", "."]
import receta as rc
from mundo.comun import MUESTRAS, caso
c = caso()
for n in ("laboratorio-rtx2060", "pavilion-gtx1660ti"):
    f = json.loads((MUESTRAS / "fichas" / f"{n}.json").read_text())
    m = rc.memoria_gb(f, c)
    print(f"{n:<22} RAM {f['ram_gib']} GiB · la mitad {f['ram_gib'] / 2:.2f} GiB {'≥' if not m else '<'} {c['RAM_WSL_MIN_GB']} → "
          + ("se queda la omisión" if not m else f"memory={m}GB ({f['ram_gib']} − {c['RAM_WINDOWS_GB']}, hacia abajo)"))
EOF
py "pc idle" <<'EOF'
# instanceIdleTimeout: milisegundos que WSL espera, sin nadie usándolo, antes de apagar la distro.
omision, kit = 15000, -1
print(f"omisión: {omision:,} ms = {omision / 1000:.0f} s sin terminales ni sesiones abiertas → se apaga, con sshd y Docker adentro")
print(f"el kit: {kit} → no se apaga sola (documentación de Microsoft: «-1 para desactivar»)")
print(f"probar-ssh.sh espera 120 s = {120 * 1000 // omision} veces la omisión: con 15000, la segunda conexión ya no encuentra a nadie")
EOF
paso "p2 envy" sh -c 'python3 pipeline/receta.py --muestra envy-rtx2060-maxq-win10 | sed -n "/^\`\`\`ini/,/^\`\`\`$/p"'
paso "p2 pavilion" sh -c 'python3 pipeline/receta.py --muestra pavilion-gtx1660ti | sed -n "/^\`\`\`ini/,/^\`\`\`$/p"'
paso "p2 verificar" python3 verificar.py wslconfig

# paso 3 · la receta
paso "p3 envy" sh -c 'python3 pipeline/receta.py --muestra envy-rtx2060-maxq-win10 | grep "^## "'
paso "p3 al dia" sh -c 'python3 pipeline/receta.py --muestra laboratorio-rtx2060-al-dia | grep "^## "'
paso "p3 receta" python3 pipeline/receta.py
paso "p3 wslconfig" sh -c 'cat receta/wslconfig; echo "($(wc -c < receta/wslconfig | tr -d " ") bytes, $(LC_ALL=C grep -c $'"'"'\r'"'"' receta/wslconfig) CR)"'
paso "p3 windows" sh -c 'sed -n "/^## 4\./,/^## 5\./p" receta/RECETA.md | sed "\$d"'
paso "p3 verificar" python3 verificar.py receta

# paso 4 · Windows y el SSH (en la laptop; en la Mac solo la llave)
paso "p4 llave" sh -c 'ssh-keygen -q -t ed25519 -N "" -f .taller/laptop-dojo -C "mac a laptop-dojo" && ls -l .taller/laptop-dojo* | awk "{print \$1, \$NF}" && head -c 80 .taller/laptop-dojo.pub && echo "…" && ssh-keygen -l -f .taller/laptop-dojo.pub | sed "s/SHA256:[^ ]*/SHA256:(su huella)/"'
paso "p4 config" sh -c 'sed -n "/^## 6\./,/^## 7\./p" receta/RECETA.md | sed -n "/^Host/,/^EOF/p"'

# paso 5 · Docker y el Toolkit: lo que hace instalar.sh (corre en la laptop)
paso "p5 pasos" grep -n "^echo \"== " wsl/instalar.sh
paso "p5 guardias" grep -n "exit 1" wsl/instalar.sh

# paso 6 · la auditoría: revisar.py
usa pipeline/revisar.py
paso "p6 secciones" grep -n "^### " entrada/entorno-crudo.txt
paso "p6 sshd" sh -c "sed -n '/^### sshd/,/^### llaves/p' entrada/entorno-crudo.txt | sed '\$d'"
paso "p6 driver-linux" sh -c 'python3 pipeline/revisar.py --muestra driver-linux | grep -E "^# |✗|!"'
paso "p6 sin-toolkit" sh -c 'python3 pipeline/revisar.py --muestra sin-toolkit | grep -E "^# |✗|!"'
paso "p6 docker-desktop" sh -c 'python3 pipeline/revisar.py --muestra docker-desktop | grep -E "^# |✗|!"'
paso "p6 driver-viejo" sh -c 'python3 pipeline/revisar.py --muestra driver-viejo | grep -E "^# |✗|!"'
paso "p6 revisar" python3 pipeline/revisar.py
paso "p6 verificar" python3 verificar.py revisar

# paso 7 · la prueba desde la Mac y «sigue prendida»
paso "p7 mac" cat entrada/mac-ssh.txt
paso "p7 se-apaga" sh -c 'python3 pipeline/revisar.py --muestra se-apaga | grep -E "^# |✗|!"'
py "p7 envy" <<'EOF'
# La ENVY de muestra (Windows 10 22H2, red NAT): su receta y sus capturas, solo los criterios de la red.
import json, sys; sys.path[:0] = ["pipeline", "."]
import receta as rc, revisar as rv
from mundo.comun import MUESTRAS, caso, leer_texto
c = caso()
r = rc.receta(json.loads((MUESTRAS / "fichas/envy-rtx2060-maxq-win10.json").read_text()), c, "0" * 64)
x = rv.revisar(leer_texto(MUESTRAS / "entorno/envy-nat.txt"), leer_texto(MUESTRAS / "mac/envy-nat.txt"), r, c, {})
for k in x["criterios"]:
    if k["id"] in ("red", "wslconfig", "firewall", "ssh-mac", "sigue-prendida"):
        print({"ok": "✓", "falta": "✗", "ojo": "!"}[k["estado"]], f"{k['id']:<15}", k["dato"])
EOF
paso "p7 verificar" python3 verificar.py revisar

# paso 8 · 5 minutos de carga: calor.py
usa pipeline/calor.py
py "pc carga" <<'EOF'
# Cuánto dura carga.sh y cuántas filas deja, con caso.env; y cuánto trabajo es una corrida de nbody.
import sys; sys.path[:0] = ["."]
from mundo.comun import caso
c = caso()
total = 30 + c["CARGA_MIN"] * 60 + 60
print(f"30 s de reposo + {c['CARGA_MIN']} min de carga + 60 s de enfriar = {total} s ≈ {total / 60:.1f} min")
print(f"filas de nvidia-smi en la carga: {c['CARGA_MIN']} × 60 / {c['MUESTREO_S']} = {c['CARGA_MIN'] * 60 // c['MUESTREO_S']} por tabla (Windows y WSL)")
n, it = 262144, 50
fl = 20 * n * n * it
print(f"nbody: 20 flops × {n:,}² parejas × {it} iteraciones = {fl:.3e} flops")
for g in (2400, 1900):
    print(f"  a {g:,} GFLOP/s: {fl / (g * 1e9):.1f} s por corrida → ≈ {c['CARGA_MIN'] * 60 / (fl / (g * 1e9)):.0f} corridas en la carga")
EOF
paso "p8 calor" sh -c "sed -n '/^### windows/,/^### wsl/p' entrada/calor-crudo.txt | sed -n '1,4p'; echo …; sed -n '/^### wsl/,/^### nbody/p' entrada/calor-crudo.txt | sed -n '1,3p'; echo …; sed -n '/^### nbody/,/^### fin/p' entrada/calor-crudo.txt | sed -n '1,4p'"
paso "p8 frena" python3 pipeline/calor.py --muestra frena
paso "p8 corta" python3 pipeline/calor.py --muestra corta
paso "p8 calor.py" python3 pipeline/calor.py
paso "p8 md" cat calor.md
paso "p8 verificar" python3 verificar.py calor

# paso 9 · listo: todo de la misma entrada
paso "p9 huellas" sh -c 'shasum -a 256 entrada/entorno-crudo.txt entrada/mac-ssh.txt receta/receta.json | cut -c1-16,65-; python3 -c "import json; print(json.dumps(json.load(open(\"entorno.json\"))[\"huellas\"], indent=1))" | cut -c1-40'
paso "final verificar" python3 verificar.py
