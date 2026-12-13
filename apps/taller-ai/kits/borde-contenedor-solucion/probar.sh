#!/usr/bin/env bash
# Corre el Guiado de la estación 5 de «IA en el borde» en una carpeta limpia, como lo haría una persona, con los archivos de
# esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el esqueleto
# en su lugar y, en entrada/, las capturas del laboratorio (las de la Mac REALES, las de la Jetson MUESTRAS). Incluye los
# comandos de los precálculos («pc …»).
# Uso: bash probar.sh <carpeta-vacía>      (≈ 10 s; sin Docker)
# Lo que hace Docker en la Mac (construir, inspeccionar, el registro, el Docker 20.10) y la Jetson de mentira los corre
# probar-jetson.sh, aparte: aquí se leen sus capturas REALES. Lo que solo pasa en la Jetson no se corre: queda pendiente en la
# página, con «donde: jetson» y sin salida.
# Las líneas de la salida que empiezan con «### » (las secciones de las capturas) van con dos espacios delante: en <carpeta>.log
# solo las secciones de este script empiezan en la columna 0.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../borde-contenedor"
D="${1:?uso: bash probar.sh <carpeta-vacía>}"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | sed -u 's/^### /  ### /' | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline -cf - .) | (cd "$D" && tar -xf -)
(cd "$D" && rm -f imagen-revisada.json imagen.md arranques.json arranques.md contenedor.json contenedor.md decision.json && rm -rf entrada/anteriores)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D" || exit 1
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" python3 --version
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -path ./imagen/camara -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts mac capturas
paso "p0 esqueleto" python3 verificar.py imagen arranques contenedor listo
paso "p0 caso" sh -c "grep -E '^[A-Z_]+=' caso.env"

# paso 1 · la receta: el Dockerfile y lo que el runtime de NVIDIA trae de la Jetson
paso "p1 dockerfile" sh -c "grep -v '^#' imagen/Dockerfile | grep -v '^\$'"
paso "p1 dockerignore" sh -c "grep -v '^#' imagen/.dockerignore"
paso "p1 csv" sh -c 'for f in mundo/csv-jetpack461/*.csv; do printf "%-18s %3s líneas · " "$(basename $f)" "$(grep -c . $f)"; cut -d, -f1 "$f" | sort | uniq -c | tr -s " " | tr "\n" " "; echo; done; grep -n "^dir\|nvinfer.so.8\$\|libcudart" mundo/csv-jetpack461/*.csv | head -8'
paso "p1 copias" sh -c 'for f in imagen/camara/*; do printf "%s  %s\n" "$(shasum -a 256 "$f" | cut -c1-16)" "$f"; done; grep "_SHA256=" caso.env | cut -c1-40'
paso "p1 bash" sh -c 'for f in jetson/*.sh mac/*.sh; do bash -n "$f" && echo "$f: sintaxis ok"; done'
paso "p1 verificar" python3 verificar.py scripts

# paso 2 · construir en la Mac (REAL: lo dejó mac/construir.sh)
paso "p2 construir" sh -c "sed -n '/^### comando/,/^### codigo/p' entrada/construir.txt | cut -c1-200; sed -n '/^### segundos/,\$p' entrada/construir.txt"
paso "p2 actualizacion" sh -c "grep -E '^#[0-9]+ (\[|CACHED|DONE)' entrada/construir-actualizacion.txt | cut -c1-110; sed -n '/^### segundos/,/^### imagen/p' entrada/construir-actualizacion.txt"
paso "p2 amd64" sh -c "grep -n 'WARN\|InvalidBaseImagePlatform' entrada/construir-amd64.txt | head -2 | cut -c1-220; sed -n '/^### imagen/,/^### fin/p' entrada/construir-amd64.txt"
paso "p2 mac" sh -c "sed -n '/^### alto/,/^### fin/p' entrada/mac-arranque.txt | cut -c1-200; echo; sed -n '/^### comando/,/^### fin/p' entrada/mac-runtime.txt"

py "pc peso" <<'EOF'
# Lo que pesa meter CUDA, cuDNN y TensorRT dentro de la imagen, antes de construirla: las dos imágenes de NVIDIA para JetPack
# 4.6.1 (bytes comprimidos de su manifiesto en nvcr.io, leídos el 2026-12-13), y lo que viaja de la tuya (REAL, de tu Mac).
import json, re, sys; sys.path[:0] = ["."]
from mundo.comun import IMAGEN_JSON, captura, caso
c = caso()
BASE_GZ, TRT_GZ = 245_507_591, 1_700_369_644       # l4t-base:r32.7.1 y l4t-tensorrt:r8.2.1-runtime (CUDA, cuDNN y TensorRT dentro)
mas = TRT_GZ - BASE_GZ
print(f"l4t-base {BASE_GZ / 1e6:,.1f} MB · l4t-tensorrt {TRT_GZ / 1e6:,.1f} MB → {mas / 1e6:,.1f} MB más por banda")
print(f"a {c['RED_MB_S']} MB/s: ≈ {mas / 1e6 / c['RED_MB_S']:.0f} s más por banda; 10 bandas: {10 * mas / 1e9:.1f} GB más")
tuya = json.loads(IMAGEN_JSON.read_text())["save"]["gz_bytes"]
base = int(re.search(r"^bytes (\d+)$", captura("respaldo").read_text(), re.M)[1])
print(f"la tuya (docker save | gzip -1): {tuya / 1e6:.1f} MB = la base {base / 1e6:.1f} (tu copia, gzip -1) + lo tuyo ≈ {(tuya - base) / 1e6:.1f}")
EOF

# paso 3 · qué va dentro de la imagen
py "p3 imagen.json" <<'EOF'
# Lo que mac/inspeccionar.sh vio de la imagen: lo de arriba, las capas propias y lo sospechoso.
import json, sys; sys.path[:0] = ["."]
from mundo.comun import IMAGEN_JSON
d = json.loads(IMAGEN_JSON.read_text())
i, b = d["imagen"], d["base"]
print(f"{i['etiqueta']} · {i['os']}/{i['arquitectura']} · {i['bytes'] / 1e6:,.0f} MB en {i['capas']} capas · base {b['nombre']} {b['bytes'] / 1e6:,.0f} MB en {b['capas']} capas")
print("entrypoint", i["entrypoint"], "· volúmenes", i["volumenes"], "· stopsignal", i["stopsignal"])
print("healthcheck", i["healthcheck"])
print("env", [e for e in i["env"] if not e.startswith("PATH")])
for c in d["capas"]:
    if not c["de_la_base"] and c["bytes"]:
        print(f"  {c['bytes'] / 1e6:>8.3f} MB  {c['creada_por'][:90]}")
print("sospechosos", d["sospechosos"], "· los mismos en la base:", d["sospechosos_base"])
print("choques con los .csv:", [(x["tipo"], x["ruta"], x["archivos"]) for x in d["csv"]["choques"]])
print("en la base:          ", [(x["tipo"], x["ruta"], x["archivos"]) for x in d["csv"]["choques_base"]])
EOF
usa pipeline/imagen.py
py "p3 revisar" <<'EOF'
# Tu revisar() con la imagen REAL y con las dos variantes que salen mal a propósito.
import json, sys; sys.path[:0] = [".", "pipeline"]
from imagen import revisar
from mundo.comun import IMAGEN_JSON, VARIANTES, caso
for nombre, p in (("la REAL", IMAGEN_JSON), ("amd64", VARIANTES / "imagen-amd64.json"), ("con engine", VARIANTES / "imagen-engine.json")):
    r = revisar(json.loads(p.read_text()), caso())
    print(f"{nombre}: ok {r['ok']} · nuevos {r['sospechosos_nuevos']} · NVIDIA_VISIBLE_DEVICES {r['nvidia_visible']}")
    for x in r["problemas"]:
        print("   ✗", x[:150])
EOF

# paso 4 · el viaje: lo que manda la primera vez y una actualización
py "pc viaje" <<'EOF'
# Lo que viaja a la Jetson, a la red del caso (RED_MB_S), antes de medirlo.
import json, math, sys; sys.path[:0] = ["."]
from mundo.comun import IMAGEN_JSON, caso
c, d = caso(), json.loads(IMAGEN_JSON.read_text())
gz = d["save"]["gz_bytes"] / 1e6
print(f"docker save | gzip -1: {gz:.1f} MB en {d['save']['s_save_gzip']} s en la Mac; a {c['RED_MB_S']} MB/s son ≈ {math.ceil(gz / c['RED_MB_S'])} s")
print(f"de eso, la base: ≈ {d['base']['bytes'] / 1e6:,.0f} MB descomprimida; si la Jetson ya la tiene, el registro no la manda")
codigo = [x for x in d["capas"] if x["creada_por"].startswith("COPY") and "arranque.py" in x["creada_por"]][-1]["bytes"]
print(f"una actualización de solo código: la capa de arranque.py, {codigo / 1e3:.1f} KB sin comprimir ≈ {codigo / 1e6 / c['RED_MB_S'] * 1000:.0f} ms")
print(f"10 bandas por save | ssh: 10 × {gz:.0f} MB = {10 * gz:,.0f} MB; por el registro, la actualización: 10 × {codigo / 1e3:.0f} KB")
EOF
paso "p4 registro" sh -c "sed -n '/^### push/,/^### catalogo/p' entrada/registro.txt | grep -c 'Pushed' | sed 's/\$/ capas subidas la primera vez/'; grep -n 'Layer already exists' entrada/registro-actualizacion.txt | wc -l | sed 's/\$/ «Layer already exists» en la actualización/'; grep -n 'Pushed' entrada/registro-actualizacion.txt; sed -n '/^### jetson/,/^### fin/p' entrada/registro.txt"
paso "p4 viaje" python3 pipeline/imagen.py
paso "p4 md" cat imagen.md
paso "p4 verificar" python3 verificar.py imagen

# paso 5 · el Docker viejo: lo que hará la Jetson (REAL: docker:20.10.21 dentro de la Mac)
paso "p5 viejo" sh -c "for s in version info daemon-json cargar correr runtime-nvidia jalar-sin-insecure daemon-json-agregar sighup; do echo \"== \$s\"; sed -n \"/^### \$s\\\$/,/^### /p\" entrada/viejo.txt | sed '1d;\$d' | cut -c1-200 | head -14; done"
paso "p5 jalar" sh -c "sed -n '/^### jalar\$/,/^### /p' entrada/viejo.txt | grep -v '^### ' | grep -vc 'Pull complete\|Download complete\|Verifying\|Waiting\|Pulling fs' | sed 's/\$/ líneas de resumen/'; sed -n '/^### jalar\$/,/^### /p' entrada/viejo.txt | grep 'Digest\|Status\|codigo\|segundos'"
paso "p5 base" sh -c "sed -n '/^### base\$/,/^### fin/p' entrada/viejo.txt | cut -c1-200"
paso "p5 respaldo" cat entrada/respaldo.txt
paso "p5 daemon_json" sh -c 'T=$(mktemp -d); cp mundo/daemon-json-jetpack461.json $T/daemon.json; python3 jetson/daemon_json.py --archivo $T/daemon.json --agregar 192.168.1.7:5005; echo "== el archivo"; cat $T/daemon.json; echo "== respaldos"; ls $T | sed "s/[0-9-]*$/<fecha>/"; rm -rf $T'
paso "p5 verificar" python3 verificar.py mac

# paso 6 · los arranques en la Jetson (MUESTRAS)
paso "p6 preparar" sh -c "sed -n '/^### revisar/,/^### fin/p' entrada/preparar.txt"
paso "p6 secciones" grep -n "^### " entrada/arranque-1.txt
paso "p6 engine" sh -c "for n in arranque-1 arranque-2; do echo \"== \$n\"; sed -n '/^### engine/,/^### pipeline/p' entrada/\$n.txt | grep -v '^###\|^  [a-z_]*=' | cut -c1-120; done"
paso "p6 sin-runtime" sh -c "sed -n '/^### gpu/,/^### fin/p' entrada/arranque-sin-runtime.txt | cut -c1-160"
usa pipeline/arranques.py
py "p6 leer" <<'EOF'
# Tu leer() con las cuatro capturas, y comparar() con la variante sin volumen.
import sys; sys.path[:0] = [".", "pipeline"]
from arranques import comparar, leer
from mundo.comun import VARIANTES, captura, caso, leer_texto
x = {n: leer(leer_texto(captura(n))) for n in ("arranque-1", "arranque-2", "arranque-sin-runtime", "mac-arranque")}
for n, r in x.items():
    print(f"{n:<21} {({k: r[k] for k in ('estado', 'llave', 's_construir', 's_arranque', 'alto', 'codigo', 'oom', 'muestra')})}")
print(comparar(*x.values(), caso()))
sv = leer(leer_texto(VARIANTES / "arranque-2-sin-volumen.txt"))
print("sin volumen:", comparar(x["arranque-1"], sv, x["arranque-sin-runtime"], x["mac-arranque"], caso())["problemas"])
EOF
paso "p6 arranques" python3 pipeline/arranques.py
paso "p6 md" cat arranques.md
paso "p6 verificar" python3 verificar.py arranques

# paso 7 · el sobrecosto y el límite de memoria
paso "p7 sobrecosto" sh -c "sed -n '/^### config/,/^### fin/p' entrada/sobrecosto.txt | grep -v 'ms_media\|veredictos\|interrumpido\|^cuadros'"
py "pc limite" <<'EOF'
# El límite de memoria, a mano, antes de escribir limite(): el pico del cgroup + el margen, en pasos de 64 MB.
import json, math, re, sys; sys.path[:0] = ["."]
from mundo.comun import ESTACION4, caso, captura
c = caso()
pico = float(re.search(r"^cgroup_pico_mb (\S+)", captura("sobrecosto").read_text().split("### dentro-memoria", 1)[1], re.M)[1])
libre = json.loads((ESTACION4 / "decision.json").read_text())["libre_mb"]
lim = math.ceil((pico + c["MARGEN_MB"]) / c["MEMORIA_PASO_MB"]) * c["MEMORIA_PASO_MB"]
print(f"pico {pico:.0f} + margen {c['MARGEN_MB']} = {pico + c['MARGEN_MB']:.0f} → {lim} MB (pasos de {c['MEMORIA_PASO_MB']})")
print(f"tope: lo libre de la estación 4 ({libre}) + lo que la banda ya usa ({pico:.0f}) = {libre + pico:,.1f} MB → {'cabe' if lim <= libre + pico else 'NO cabe'}")
EOF
usa pipeline/contenedor.py
py "p7 sobrecosto-fn" <<'EOF'
# Tu sobrecosto() con la muestra y con la variante OOM, y limite() con dos casos.
import sys; sys.path[:0] = [".", "pipeline"]
from contenedor import limite, sobrecosto
from mundo.comun import VARIANTES, captura, caso, leer_texto
c = caso()
for nombre, p in (("muestra", captura("sobrecosto")), ("--memory 512m", VARIANTES / "sobrecosto-oom.txt")):
    s = sobrecosto(leer_texto(p), c)
    print(f"{nombre}: {({k: s[k] for k in ('fps_fuera', 'fps_dentro', 'pct', 'oom', 'codigo_dentro', 'pico_mb', 'nvmap_mb')})}")
    for x in s["problemas"]:
        print("   ✗", x)
print(limite(812, 2215.2, c), limite(2900, 100, c))
EOF
paso "p7 contenedor" python3 pipeline/contenedor.py
paso "p7 md" cat contenedor.md
paso "p7 verificar" python3 verificar.py contenedor

# paso 8 · listo
paso "p8 decision" cat decision.json
paso "final verificar" python3 verificar.py
