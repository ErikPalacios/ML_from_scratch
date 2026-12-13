#!/usr/bin/env bash
# Corre el Guiado de la estación 6 de «IA en el borde» en una carpeta limpia, como lo haría una persona, con los archivos de
# esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el esqueleto
# en su lugar y, en entrada/, las capturas del laboratorio (las de la Mac REALES, las de la Jetson MUESTRAS). Incluye los
# comandos de los precálculos («pc …»).
# Uso: bash probar.sh <carpeta-vacía>      (≈ 15 s; sin Docker)
# Lo que hace Docker en la Mac (Python 3.6, SQLite 3.22, la red cortada, kill -9, el disco lleno) lo corre mac/probar-py36.sh,
# aparte (probar-jetson.sh): aquí se leen sus capturas REALES. Lo que solo pasa en la Jetson no se corre: queda pendiente en la
# página, con «donde: jetson» y sin salida.
# Las líneas de la salida que empiezan con «### » van con dos espacios delante: en <carpeta>.log solo las secciones de este
# script empiezan en la columna 0.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../borde-offline"
D="${1:?uso: bash probar.sh <carpeta-vacía>}"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | sed -u 's/^### /  ### /' | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

# (sin --exclude ./pipeline: el tar de macOS también dejaría fuera mundo/esqueleto/pipeline)
(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./secretos -cf - .) | (cd "$D" && tar -xf -)
(cd "$D" && rm -rf pipeline && rm -f cuentas.json entrega.json entrega.md cortes.json cortes.md disco.json disco.md offline.md decision.json && rm -rf entrada/anteriores)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D" || exit 1
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" python3 --version
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts receptor py36 mac capturas
paso "p0 esqueleto" python3 verificar.py entrega cortes disco listo
paso "p0 caso" sh -c "grep -E '^[A-Z_]+=' caso.env"

# paso 1 · el evento, el id y el buffer
paso "p1 evento" sh -c "sed -n '/^CAMPOS = {/,/^}/p' imagen/offline/evento.py; grep -n 'def hacer_id' -A4 imagen/offline/evento.py"
paso "p1 esquema" sh -c "sed -n '/^ESQUEMA = /,/^\"\"\"/p' imagen/offline/buffer.py | head -40"
paso "p1 pragmas" sh -c "grep -n 'PRAGMA' imagen/offline/buffer.py | head -14"
paso "p1 guardar" sh -c "grep -n 'def guardar' -A22 imagen/offline/buffer.py"
paso "p1 atomico" sh -c "grep -n 'def escribir_atomico' -A20 imagen/offline/buffer.py"
paso "p1 py36" sh -c "sed -n '/^### version/,/^### escrituras/p' entrada/mac-py36.txt"

py "pc bytes" <<'PY'
# Cuánto pesa un evento y cuánto viaja al día, contra el video (antes de medir nada en la Jetson).
import sys; sys.path[:0] = ["."]
from mundo.comun import caso, captura, secciones, kv, leer_texto
c = caso()
e = kv(secciones(leer_texto(captura("mac-py36")))["escrituras"])
dia = c["HORAS_DIA"] * 3600 / c["SEG_PRODUCTO"]
jb = float(e["json_bytes"])
print(f"eventos al día: {c['HORAS_DIA']} h × 3600 / {c['SEG_PRODUCTO']} s = {dia:,.0f}")
print(f"un evento (JSON, REAL de tu Mac): {jb:.0f} B → {jb * dia / 1e6:.1f} MB/día")
v = c["VIDEO_MBPS"] * 1e6 / 8 * 3600 * c["HORAS_DIA"] / 1e6
print(f"el video a {c['VIDEO_MBPS']} Mb/s: {v:,.0f} MB/día = {v / 1000:.1f} GB → {v / (jb * dia / 1e6):,.0f} veces más")
print(f"fotos dudosas al tope: {c['FOTO_MAX_HORA']} × {c['HORAS_DIA']} = {c['FOTO_MAX_HORA'] * c['HORAS_DIA']} × {c['FOTO_KB']} KB = {c['FOTO_MAX_HORA'] * c['HORAS_DIA'] * c['FOTO_KB'] / 1024:.1f} MB/día")
PY
py "pc escrituras" <<'PY'
# Lo que de verdad se escribe en la microSD por un commit por evento (REAL de tu Mac, SQLite 3.22 en Docker).
import sys; sys.path[:0] = ["."]
from mundo.comun import caso, captura, secciones, kv, leer_texto
c = caso()
e = kv(secciones(leer_texto(captura("mac-py36")))["escrituras"])
dia = c["HORAS_DIA"] * 3600 / c["SEG_PRODUCTO"]
for k in ("eventos", "json_bytes", "escritos_bytes", "bytes_por_evento", "commits_por_s", "base_bytes", "base_bytes_por_evento"):
    print(f"{k:<22} {e.get(k)}")
b = float(e["bytes_por_evento"]); jb = float(e["json_bytes"])
print(f"→ {b * dia / 1e6:,.0f} MB/día escritos por {jb * dia / 1e6:.1f} MB/día de JSON útil ({b / jb:.0f}×)")
print(f"la base crece {float(e['base_bytes_por_evento']) * dia / 1e6:.0f} MB/día sin enviar → {c['BUFFER_MAX_MB']} MB aguantan "
      f"{c['BUFFER_MAX_MB'] / (float(e['base_bytes_por_evento']) * dia / 1e6):.1f} días (DIAS_MIN = {c['DIAS_MIN']})")
PY
py "pc lotes" <<'PY'
# Un commit por evento contra lotes: lo que se pierde en un corte de luz y lo que se escribe (decisión de la estación: uno por
# evento). Con lotes de N, un corte se lleva hasta N eventos; las escrituras bajan, pero no N veces (las páginas de la tabla y
# del índice se escriben igual).
import sys; sys.path[:0] = ["."]
from mundo.comun import caso
c = caso()
for n in (1, 10, 50):
    print(f"lote de {n:>2}: un corte pierde hasta {n:>2} eventos = {n * c['SEG_PRODUCTO']:.0f} s de banda sin registro")
PY

# paso 2 · la imagen, los dos contenedores y el receptor
paso "p2 dockerfile" sh -c "grep -v '^#' imagen/Dockerfile | grep -v '^\$'"
paso "p2 construir" sh -c "sed -n '/^### capas/,/^### historia/p' entrada/construir.txt; grep -E '^(segundos|imagen) ' entrada/construir.txt"
paso "p2 arranque" sh -c "sed -n '/^### sin_socket/,/^### fin/p' entrada/mac-arranque.txt | cut -c1-200"
paso "p2 servicio" sh -c "sed -n '/^### comandos/,/^### systemd/p' entrada/servicio.txt | fold -w 200; sed -n '/^### espera/,/^### linea/p' entrada/servicio.txt"
paso "p2 receptor" sh -c "sed -n '1,40p' mac/receptor.py"
paso "p2 seguridad" sh -c "sed -n '/^### red_permitida/,/^### log_receptor/p' entrada/mac-seguridad.txt | cut -c1-160"
paso "p2 verificar" python3 verificar.py scripts receptor py36 mac

# paso 3 · las cuentas (offline.py: cuentas)
usa pipeline/offline.py
py "p3 cuentas" <<'PY'
import json, sys; sys.path[:0] = [".", "pipeline"]
from mundo.comun import caso
import offline
m = offline.medido()
print(json.dumps(offline.cuentas(caso(), m), ensure_ascii=False, indent=1))
PY

# paso 4 · se va la red (entrega.py)
paso "p4 linea" sh -c "sed -n '/^### linea/,/^### tiempos/p' entrada/sin-red.txt | head -12; echo …; sed -n '/^### tiempos/,/^### despues/p' entrada/sin-red.txt"
paso "p4 mac-red" sh -c "sed -n '/^### tiempos/,/^### despues/p' entrada/mac-red.txt; sed -n '/^### logs_enviador/,/^### fin/p' entrada/mac-red.txt"
paso "p4 kill" sh -c "sed -n '/^### morir/,/^### kill9_banda/p' entrada/mac-kill.txt"
usa pipeline/entrega.py
paso "p4 entrega" python3 pipeline/entrega.py
paso "p4 md" cat entrega.md
paso "p4 verificar" python3 verificar.py entrega

# paso 5 · se va la luz (cortes.py)
paso "p5 contenedores" sh -c "sed -n '/^### boot/,/^### antes/p' entrada/despues-del-corte.txt; sed -n '/^### contenedores/,/^### buffer/p' entrada/despues-del-corte.txt"
paso "p5 mac" sh -c "sed -n '/^### kill9_banda/,/^### despues/p' entrada/mac-kill.txt"
usa pipeline/cortes.py
paso "p5 cortes" python3 pipeline/cortes.py
paso "p5 md" cat cortes.md
paso "p5 verificar" python3 verificar.py cortes

# paso 6 · se llena el disco (disco.py)
paso "p6 logs" sh -c "sed -n '/^### tiempos/,/^### despues/p' entrada/disco-lleno.txt; sed -n '/^### logs_banda/,/^### logs_enviador/p' entrada/disco-lleno.txt | grep '^!'"
paso "p6 mac" sh -c "sed -n '/^### disco_lleno/,/^### envio/p' entrada/mac-py36.txt; sed -n '/^### tiempos/,/^### despues/p' entrada/mac-disco.txt"
usa pipeline/disco.py
paso "p6 disco" python3 pipeline/disco.py
paso "p6 md" cat disco.md
paso "p6 verificar" python3 verificar.py disco

# paso 7 · lo que se llevan las estaciones 7 y 8
paso "p7 offline" python3 pipeline/offline.py
paso "p7 md" cat offline.md
paso "p7 decision" sh -c "python3 -m json.tool decision.json | head -60"
paso "p7 verificar" python3 verificar.py

# Construir solo: reiniciar, la solución otra vez, todo en verde
paso "solo reiniciar" python3 mundo/reiniciar.py
paso "solo esqueleto" python3 verificar.py entrega cortes disco listo
for f in offline entrega cortes disco; do usa pipeline/$f.py; done
paso "solo rehacer" sh -c "python3 pipeline/entrega.py && python3 pipeline/cortes.py && python3 pipeline/disco.py && python3 pipeline/offline.py"
paso "solo verificar" python3 verificar.py
