#!/usr/bin/env bash
# Corre el Guiado de la estación 7 de «IA en el borde» en una carpeta limpia, como lo haría una persona, con los archivos de
# esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el esqueleto
# en su lugar y, en entrada/, las capturas del laboratorio (las de la Mac REALES, las de la Jetson y la laptop MUESTRAS).
# Uso: DOJO_A4=~/dojo-a4 bash probar.sh <carpeta-vacía>      (≈ 3 min; sin Docker; pide el kit de la estación 4 de «Tu GPU en
# casa» con su .venv, sus fotos y sus pesos de la Mac: el campo simulado y el reentreno corto corren de verdad, en MPS)
# Lo que corre en Docker (probar-py36, probar-rollback) y en la Jetson no se corre aquí: se leen sus capturas.
# Las líneas de la salida que empiezan con «### » van con dos espacios delante: en <carpeta>.log solo las secciones de este
# script empiezan en la columna 0.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../borde-ota"
D="${1:?uso: bash probar.sh <carpeta-vacía>}"; LOG="$D.log"
A4="${DOJO_A4:-$HOME/dojo-a4}"; PY="${DOJO_A4_PY:-$A4/.venv/bin/python}"
[ -x "$PY" ] && [ -f "$A4/modelo/model.onnx" ] || { echo "✗ falta el kit de la estación 4 en $A4 (DOJO_A4) con .venv y modelo/"; exit 1; }
rm -rf "$D" "$D-b7"; mkdir -p "$D" "$D-b7"; : > "$LOG"
export DOJO_B7="$D-b7"                         # el campo, el reentreno y los paquetes: fuera del kit, como ~/dojo-b7
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | sed -u 's/^### /  ### /' | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo -cf - .) | (cd "$D" && tar -xf -)
(cd "$D" && rm -rf pipeline lazo.json lazo.md paquete.json decision.json ota.md entrada/anteriores)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D" || exit 1
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" python3 --version
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts ranuras rollback mac capturas
paso "p0 esqueleto" python3 verificar.py lazo paquete criterio listo
paso "p0 caso" sh -c "grep -E '^[A-Z_]+=' caso.env"
paso "p0 criterio" sh -c "python3 -c 'import json; d=json.load(open(\"entrada/criterio.json\")); [print(k, d[k]) for k in d if k not in (\"nota\", \"esquema\")]'"
paso "p0 de-otras" sh -c "cd mundo/de-otras && shasum -a 256 -c SHA256SUMS"

# paso 1 · el lazo: las dudosas de la banda, etiquetadas por una persona
paso "p1 simular" "$PY" mac/simular_campo.py --a4 "$A4"
paso "p1 eventos" sh -c "head -4 \"$DOJO_B7/campo/eventos.csv\"; wc -l < \"$DOJO_B7/campo/eventos.csv\""
paso "p1 hoja" python3 mac/etiquetar.py
paso "p1 fila" sh -c "head -3 \"$DOJO_B7/campo/etiquetas.csv\""
paso "p1 lazo-esqueleto" python3 pipeline/lazo.py
usa pipeline/lazo.py
paso "p1 etiquetar" python3 mac/etiquetar.py --desde-verdad "$DOJO_B7/campo/verdad.csv"
paso "p1 lazo" python3 pipeline/lazo.py
paso "p1 lazo-md" cat lazo.md
paso "p1 verificar" python3 verificar.py lazo
py "pc error-campo" <<'PY'
# ¿Cuánto se puede creer una exactitud medida con pocas fotos de campo-test? El error estándar de una proporción.
import json, math
d = json.load(open("lazo.json"))
n = d["campo_test"]
for p in (0.55, 0.70):
    print(f"con {n} fotos y exactitud {p:.0%}: ± {100 * math.sqrt(p * (1 - p) / n):.1f} pt (un error estándar)")
print(f"para ± 2 pt con p = 70 % harían falta {math.ceil(0.7 * 0.3 / 0.02 ** 2)} fotos de campo-test")
PY

# paso 2 · reentrenar: el ensayo corto en la Mac (MPS)
paso "p2 reentrenar" "$PY" laptop/reentrenar.py --a4 "$A4" --campo "$DOJO_B7/campo" --salida "$DOJO_B7/reentreno" --dispositivo mps --subconjunto 8 --epocas 1
paso "p2 captura" sh -c "sed -n '/^### config/,/^### reentreno_json/p' \"$DOJO_B7/reentreno/reentreno.txt\""
paso "p2 laptop" sh -c "sed -n '/^### config/,/^### reentreno_json/p' entrada/reentreno.txt"
paso "p2 pesos" "$PY" -c "import torch; ck = torch.load('$DOJO_B7/reentreno/pesos.pt', map_location='cpu', weights_only=True); print('weights_only=True ok ·', sorted(ck['meta']))"

# paso 3 · el gate y el paquete
paso "p3 paquete-esqueleto" "$PY" pipeline/paquete.py --reentreno "$DOJO_B7/reentreno"
usa pipeline/paquete.py
paso "p3 paquete" "$PY" pipeline/paquete.py --reentreno "$DOJO_B7/reentreno"
paso "p3 manifiesto" sh -c "python3 -c 'import json,glob; m=json.load(open(glob.glob(\"$DOJO_B7/paquete/m2-*/manifiesto.json\")[0])); print(json.dumps({k: m[k] for k in m if k != \"archivos\"}, indent=1)); [print(\" \", k, v[:12]) for k, v in sorted(m[\"archivos\"].items())]'"
paso "p3 tamano" sh -c "du -sh \"$DOJO_B7\"/paquete/m2-*; du -sh \"$DOJO_B7\"/paquete/m2-*/verificacion"
paso "p3 verificar" python3 verificar.py paquete
py "pc red" <<'PY'
# Cuánto tarda en viajar el paquete por la red de la bodega (antes de medirlo con llevar.sh).
import glob, os
p = glob.glob(os.environ["DOJO_B7"] + "/paquete/m2-*")[0]
b = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(p) for f in fs)
for mbs in (1, 10, 50):
    print(f"{b / 1e6:.0f} MB a {mbs} MB/s: {b / 1e6 / mbs:.0f} s")
PY

# paso 4 · las ranuras A/B
paso "p4 estado" sh -c "grep -n 'def poner_en_ranura' -A6 imagen/ota/ranuras.py; grep -n 'def reparar' -A3 imagen/ota/ranuras.py"
paso "p4 probar" bash mac/probar-ranuras.sh "$PWD/.taller/ranuras.txt"
paso "p4 verificar" python3 verificar.py ranuras

# paso 5 · la ventana
paso "p5 memoria" sh -c "sed -n '/^### en_caliente/,/^### tope_ventana/p' entrada/construir-b.txt | grep -E '^(memavailable|necesita|cabe|codigo)'"
paso "p5 ventana" sh -c "sed -n '/^### ventana/,/^### logs_banda/p' entrada/construir-b.txt | head -14"
py "pc ventana" <<'PY'
# Lo que cuesta la ventana: la banda parada mientras TensorRT construye (estación 5), en productos sin revisar.
import sys; sys.path[:0] = ["."]
from mundo.comun import caso
c = caso()
s = float(c["S_CONSTRUIR_B5"])
print(f"construir: {s} s (estación 5) → ≥ {s / float(c['SEG_PRODUCTO']):.0f} productos sin revisar (uno cada {c['SEG_PRODUCTO']} s), más parar y arrancar")
print(f"memoria: con la banda corriendo hay {c['LIBRE_CON_BANDA_MIB']} MiB; construir pide {int(c['WORKSPACE_MIB']) + int(c['RESERVA_CONSTRUIR_MIB'])} → no cabe en caliente")
PY

# paso 6 · el criterio de la sombra y de la vigilancia
paso "p6 criterio-esqueleto" python3 verificar.py criterio
usa pipeline/criterio.py
paso "p6 verificar" python3 verificar.py criterio rollback
py "pc pares" <<'PY'
# ¿Por qué 1,000 pares? El error estándar de la diferencia pareada de dudosos (p ≈ 8 %, discordantes ≈ 10 %).
import math
for n in (300, 1000, 3000):
    print(f"{n} pares: ± {100 * math.sqrt(0.10 / n):.2f} pt; a un producto cada 1.5 s son {n * 1.5 / 60:.0f} min de sombra")
PY
py "pc vigilancia" <<'PY'
# El límite de la vigilancia: base 5 %, 400 productos, z = 3.
import math
b, n = 0.05, 400
ee = math.sqrt(b * (1 - b) / n)
print(f"ee = {ee:.4f} → límite {b + 3 * ee:.2%}: con 400 productos, 33 dudosos confirma y 34 regresa")
PY

# paso 7 · la imagen y las pruebas de la Mac (sus capturas REALES)
paso "p7 dockerfile" sh -c "grep -vE '^\s*#|^\s*$' imagen/Dockerfile"
paso "p7 construir" sh -c "sed -n '/^### imagen/,/^### fin/p' entrada/construir.txt | head -14"
paso "p7 py36" sh -c "sed -n '/^### lados/,/^### fin/p' entrada/mac-py36.txt"
paso "p7 rollback" sh -c "grep -E '^(### |✓|✗|fallas|segundos)' entrada/mac-rollback.txt"

# paso 8 · la Jetson: la hoja de corrida (sus capturas, MUESTRA en el kit)
paso "p8 capturas" sh -c 'for f in preparar jalar servicio adoptar instalar construir-b sombra-iniciar evaluar promover vigilancia historial reentreno; do printf "%-15s %s\n" "$f" "$(head -1 entrada/$f.txt | cut -c1-90)"; done'
paso "p8 evaluar" sh -c "sed -n '/^### evaluar/,/^### codigo/p' entrada/evaluar.txt"
paso "p8 vigilancia" sh -c "sed -n '/^### espera/,/^### fin/p' entrada/vigilancia.txt | tail -6"

# paso 9 · lo que se lleva la estación 8
paso "p9 ota-esqueleto" python3 pipeline/ota.py
usa pipeline/ota.py
paso "p9 ota" python3 pipeline/ota.py
paso "p9 md" cat ota.md
paso "p9 decision" sh -c "python3 -c 'import json; d=json.load(open(\"decision.json\")); print(json.dumps({k: d[k] for k in (\"esquema\", \"muestra\", \"activa\", \"anterior\", \"ventana\", \"imagen\")}, indent=1))'"
paso "p9 verificar" python3 verificar.py

# ronda solo: el esqueleto otra vez (y de regreso)
paso "solo reiniciar" python3 mundo/reiniciar.py
paso "solo verificar" python3 verificar.py lazo paquete criterio listo
for f in lazo paquete criterio ota; do usa pipeline/$f.py; done
python3 pipeline/lazo.py > /dev/null; "$PY" pipeline/paquete.py --reentreno "$DOJO_B7/reentreno" > /dev/null; python3 pipeline/ota.py > /dev/null
paso "final" python3 verificar.py
