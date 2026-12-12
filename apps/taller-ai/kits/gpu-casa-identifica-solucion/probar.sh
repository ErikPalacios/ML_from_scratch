#!/usr/bin/env bash
# Corre el Guiado de la estación 1 de «Tu GPU en casa» en una carpeta limpia, como lo haría una persona, con los archivos
# de esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar y, en entrada/, la MUESTRA del laboratorio. Incluye los comandos de los precálculos («pc …»).
# Uso: bash probar.sh <carpeta-vacía>    (≈ 1 min; crea su .venv con python3 e instala requirements.txt)
# Lo que solo pasa en la laptop (leer-equipo.ps1 y los comandos de PowerShell) no se corre aquí: queda pendiente en la
# página, con «donde: propia» y sin salida. Nada de lo que sale de la laptop se inventa.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../gpu-casa-identifica"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude .venv --exclude equipo.json \
  --exclude prediccion.json --exclude prediccion.md -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller

# paso 0 · el mundo
paso "p0 venv" sh -c 'python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt 2>&1 | grep -v "^\[notice\]"; .venv/bin/python --version; .venv/bin/pip show jsonschema | grep -E "^(Name|Version)"'
source .venv/bin/activate
paso "p0 arbol" sh -c 'find . -path ./.venv -prune -o -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python verificar.py mundo entrada
paso "p0 esqueleto" python verificar.py esquema ficha fila escalera avisos prediccion

# paso 1 · leer la laptop: lo que dice cada fuente (en la Mac, con la muestra del laboratorio)
paso "p1 secciones" grep -n "^### " entrada/equipo-crudo.txt
paso "p1 consulta" sh -c "sed -n '/^### nvidia-smi-consulta/,/^### nvidia-smi\$/p' entrada/equipo-crudo.txt | tr -d '\r' | sed '\$d'"
paso "p1 tabla" sh -c "sed -n '/^### nvidia-smi\$/,/^### windows/p' entrada/equipo-crudo.txt | tr -d '\r' | sed -n '2,13p'"
paso "p1 video" sh -c "sed -n '/^### video/,/^### bateria/p' entrada/equipo-crudo.txt | tr -d '\r' | sed '\$d'"
paso "p1 al dia" sh -c "sed -n '/^### nvidia-smi-consulta/,/^### nvidia-smi\$/p' mundo/muestras/laboratorio-rtx2060-al-dia.txt | tr -d '\r' | sed '\$d'"
py "pc adapterram" <<'EOF'
# Windows guarda la memoria de la tarjeta (AdapterRAM) en un entero de 32 bits: no pasa de 4 GiB.
b = 4293918720                       # lo que dice la muestra del laboratorio para la NVIDIA
print(f"AdapterRAM {b:,} bytes = {b / 2**20:,.0f} MiB = {b / 2**30:.3f} GiB")
print(f"el tope de un uint32: {2**32 - 1:,} bytes = {(2**32 - 1) / 2**30:.3f} GiB")
print(f"nvidia-smi: 6,144 MiB = {6144 / 1024:.0f} GiB → la VRAM se lee de nvidia-smi, no de Windows")
EOF
py "pc driver" <<'EOF'
# El número de driver que muestra Windows (DriverVersion) contra el de NVIDIA: los últimos 5 dígitos, con el punto antes de los 2 finales.
for w in ("27.21.14.5671", "32.0.15.8157"):
    d = w.replace(".", "")[-5:]
    print(f"Windows {w:<14} → últimos 5 dígitos {d} → NVIDIA {d[:3]}.{d[3:]}")
EOF

# paso 2 · el script de la laptop y lo que escribe
paso "p2 ascii" python -c "b = open('windows/leer-equipo.ps1', 'rb').read(); print(f'leer-equipo.ps1: {len(b):,} bytes · {sum(x > 127 for x in b)} fuera de ASCII · BOM: {b[:3] == bytes([0xEF, 0xBB, 0xBF])}')"
paso "p2 param" sed -n '/^param(/,/^)/p' windows/leer-equipo.ps1
paso "p2 escribe" grep -n "WriteAllLines\|UTF8Encoding" windows/leer-equipo.ps1
paso "p2 xxd" sh -c 'xxd entrada/equipo-crudo.txt | head -2'
paso "p2 utf16" sh -c 'printf "\377\376" > .taller/u16.txt; iconv -f UTF-8 -t UTF-16LE entrada/equipo-crudo.txt >> .taller/u16.txt; xxd .taller/u16.txt | head -2; python -c "open(\".taller/u16.txt\", encoding=\"utf-8\").read()" 2>&1 | tail -1'
paso "p2 verificar" python verificar.py entrada

# paso 3 · el contrato: equipo.schema.json
usa equipo.schema.json
paso "p3 verificar" python verificar.py esquema
py "p3 una mala" <<'EOF'
# Una ficha con la VRAM como texto y sin driver, contra tu esquema: los errores que da.
import copy, json
from jsonschema import Draft202012Validator
v = Draft202012Validator(json.load(open("equipo.schema.json")))
f = copy.deepcopy(json.load(open("mundo/fichas-ejemplo.json"))["laboratorio-rtx2060"])
f["gpu"]["vram_mib"] = "6144 MiB"
del f["gpu"]["driver"]
for e in sorted(v.iter_errors(f), key=lambda e: list(e.path)):
    print(f"{'.'.join(map(str, e.path)) or '(raíz)'}: {e.message}")
EOF

# paso 4 · ficha.py: de la captura a equipo.json
usa pipeline/ficha.py
paso "p4 pavilion" python pipeline/ficha.py --muestra pavilion-gtx1660ti
paso "p4 sin driver" python pipeline/ficha.py --muestra sin-driver
paso "p4 ficha" python pipeline/ficha.py
paso "p4 json" sh -c 'python -c "import json; f = json.load(open(\"equipo.json\")); print(json.dumps({k: f[k] for k in (\"muestra\", \"fuente\", \"gpu\", \"windows\")}, ensure_ascii=False, indent=2))"'
paso "p4 huella" shasum -a 256 entrada/equipo-crudo.txt
paso "p4 verificar" python verificar.py ficha

# paso 5 · la fila y los avisos
usa pipeline/predecir.py
py "p5 filas" <<'EOF'
# La fila de la tabla de la rama para cada muestra: qué tarjeta es y qué cambia.
import sys; sys.path[:0] = ["pipeline", "."]
import ficha as fc, predecir as pr
from mundo.comun import MUESTRAS, catalogo, sha256_de
cat = catalogo()
for p in sorted(MUESTRAS.glob("*.txt")):
    if p.stem == "sin-driver":
        continue
    f = fc.armar_ficha(fc.leer_crudo(p), sha256_de(p), cat, p.name)
    r = pr.fila(f["gpu"], cat)
    print(f"{p.stem:<28} {f['gpu']['nombre']:<34} → {r['id'] or '—':<12} cc {r['cc']} · tensor {r['tensor_cores']} · vllm {r['vllm']}")
EOF
py "p5 avisos win10" <<'EOF'
# Los avisos de la ENVY con Windows 10 22H2: lo que falta antes de la estación 2.
import sys; sys.path[:0] = ["pipeline", "."]
import ficha as fc, predecir as pr
from mundo.comun import MUESTRAS, caso, catalogo, sha256_de
cat, p = catalogo(), MUESTRAS / "envy-rtx2060-maxq-win10.txt"
f = fc.armar_ficha(fc.leer_crudo(p), sha256_de(p), cat, p.name)
for a in pr.avisos(f, caso(), cat):
    print({"ok": "✓", "falta": "✗", "ojo": "!"}[a["estado"]], f"{a['que']:<16}", a["texto"])
EOF
paso "p5 verificar" python verificar.py fila avisos

# paso 6 · la escalera y la predicción
py "pc kv" <<'EOF'
# El KV cache de Qwen3 4B por token y por conversación, y el presupuesto de una GPU de 6 GB con caso.env.
import json, sys; sys.path[:0] = ["pipeline", "."]
import predecir as pr
from mundo.comun import caso, catalogo
c, cat = caso(), catalogo()
m = next(x for x in cat["modelos"] if x["repo"] == "Qwen/Qwen3-4B-AWQ")
kv = pr.kv_por_token(m)
print(f"KV por token: 2 × {m['capas']} capas × {m['cabezas_kv']} cabezas KV × {m['dim_cabeza']} × 2 bytes = {kv:,} bytes")
print(f"una conversación de {c['CONTEXTO']:,} tokens: {c['CONTEXTO'] * kv / 2**30:.4f} GiB")
pres = 6144 / 1024 * c["UTIL"] - c["PROGRAMA_GIB"]
print(f"presupuesto: 6,144 MiB / 1024 × {c['UTIL']} − {c['PROGRAMA_GIB']} GiB = {pres:.2f} GiB")
w = m["bytes_pesos"] / 2**30
print(f"Qwen3-4B-AWQ: {m['bytes_pesos']:,} bytes = {w:.2f} GiB → quedan {pres - w:.2f} GiB → {int((pres - w) // (c['CONTEXTO'] * kv / 2**30))} conversaciones")
EOF
paso "pc pesos" sh -c 'python pipeline/predecir.py --muestra laboratorio-rtx2060 | grep "^| "'
paso "p6 1650" python pipeline/predecir.py --muestra victus-gtx1650
paso "p6 prediccion" python pipeline/predecir.py
paso "p6 verificar" python verificar.py escalera prediccion

# paso 7 · tu laptop: lo que se puede en la Mac (la captura de la laptop queda pendiente)
paso "p7 todas" sh -c 'for m in laboratorio-rtx2060-al-dia envy-rtx2060-maxq-win10 pavilion-gtx1660ti victus15-rtx2050; do python pipeline/predecir.py --muestra $m | grep -E "^# |El más grande|✗"; echo; done'
paso "final verificar" python verificar.py
