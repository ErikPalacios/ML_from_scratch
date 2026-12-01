#!/usr/bin/env bash
# Corre el Guiado de la estación 8 de IA Privada en una carpeta limpia, como lo haría una persona, con los archivos de
# esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar. Incluye los comandos de los precálculos «En el dojo» (secciones «pc …»).
# Uso: bash probar.sh <carpeta-vacía>    (≈ 35 min; crea su .venv con python3; baja ≈ 1.3 GB de imágenes)
# Con DOJO_MODELOS=/otra/copia enlaza los modelos de ahí en vez de bajarlos (1.4 GB).
# Necesita Docker Desktop abierto, OpenSSL 3+, ≈ 12 GB libres y libres los puertos 23750, 24000, 29090, 29093, 29932.
# Borra el servidor del dojo que hubiera (los contenedores dojo-entrega-*): es uno solo por Mac.
# Lo que solo pasa en una GPU (empacar e instalar la variante del paso 6) no se corre aquí: queda pendiente en la página.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../ia-privada-entrega"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python ".taller/py-${n// /-}.py"; }
zona() { python mundo/red.py correr -- "$@"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude modelo --exclude resultados --exclude .respaldo --exclude .venv \
  --exclude .docker --exclude fabrica --exclude servidor --exclude pila-gpu --exclude pila-rota -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller
python3 mundo/novedades.py v1 > /dev/null

# paso 0 · el mundo
paso "p0 venv" sh -c 'python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt 2>&1 | grep -v "^\[notice\]"; .venv/bin/python --version; openssl version; docker version --format "Docker {{.Server.Version}}"'
source .venv/bin/activate
python mundo/servidor.py borrar > /dev/null 2>&1
paso "p0 modelos" python mundo/modelos.py
paso "p0 servidor" python mundo/servidor.py arrancar
paso "p0 probar" python mundo/servidor.py probar
paso "p0 llaves" python mundo/llaves.py crear
paso "p0 verificar" python verificar.py mundo
paso "p0 esqueleto" python verificar.py pila paquete

# paso 1 · la pila
usa pila/compose.yaml
paso "p1 config" sh -c 'SECRETOS=$PWD/servidor/secretos DOCKER_CONFIG=$PWD/.docker docker compose -f pila/compose.yaml --env-file .taller/imagenes-prueba.env config --no-env-resolution --images 2>&1 | head -8'
paso "p1 verificar" python verificar.py pila

# paso 2 · la fábrica
usa pipeline/empacar.py
paso "p2 empacar" python pipeline/empacar.py v1
paso "p2 paquete" sh -c 'ls -la fabrica/paquetes/despacho-v1/ fabrica/paquetes/despacho-v1/imagenes/ | grep -v "^total"; cat fabrica/paquetes/despacho-v1/imagenes.env; head -c 900 fabrica/paquetes/despacho-v1/MANIFIESTO.json; echo; wc -c fabrica/paquetes/despacho-v1/MANIFIESTO.sig'
paso "p2 firma" sh -c 'openssl pkeyutl -verify -rawin -pubin -inkey servidor/confianza/integrador.pub -in fabrica/paquetes/despacho-v1/MANIFIESTO.json -sigfile fabrica/paquetes/despacho-v1/MANIFIESTO.sig; python mundo/llaves.py ver'
paso "p2 verificar" python verificar.py paquete

# paso 3 · el instalador
usa pipeline/instalar.py
paso "p3 usb" python mundo/usb.py copiar despacho-v1
paso "p3 revisar" sh -c 'time python mundo/red.py correr -- python pipeline/instalar.py revisar servidor/usb/despacho-v1'
paso "p3 instalar" sh -c 'time python mundo/red.py correr -- python pipeline/instalar.py instalar servidor/usb/despacho-v1'
paso "p3 estado" sh -c 'python mundo/servidor.py estado; python pipeline/instalar.py estado'
paso "p3 verificar" python verificar.py usb rechazos instalada

# precálculos en el dojo, con la v1 instalada
paso "pc disco" sh -c 'DOCKER_CONFIG=$PWD/.docker DOCKER_HOST=tcp://127.0.0.1:23750 docker system df; du -sh fabrica/cache fabrica/paquetes/despacho-v1 servidor/versiones/v1 2>/dev/null'
py "pc sha" <<'EOF2'
# Cuánto tarda revisar el sha256 de todo el paquete (lo que hace el instalador antes de creerle), y a qué ritmo.
import sys, time; sys.path.insert(0, ".")
from pathlib import Path
from mundo.comun import sha256_archivo
p = Path("servidor/usb/despacho-v1")
t0, total = time.time(), 0
for f in sorted(p.rglob("*")):
    if f.is_file():
        sha256_archivo(f); total += f.stat().st_size
s = time.time() - t0
print(f"{total / 1e9:.2f} GB en {s:.1f} s = {total / 1e9 / s:.2f} GB/s")
print(f"el paquete del despacho (≈ 31 GB) a ese ritmo: ≈ {31 / (total / 1e9 / s):.0f} s")
EOF2

# paso 4 · nada sale
usa pipeline/sin_salida.py
paso "p4 sin salida" python pipeline/sin_salida.py
paso "p4 verificar" python verificar.py sin-salida

# paso 5 · actualizar y regresar
usa pipeline/simulacro.py
paso "p5 novedades" python mundo/novedades.py v2
paso "p5 empacar v2" sh -c 'time python pipeline/empacar.py v2'
py "pc capas" <<'EOF2'
# Qué trae de nuevo la v2: los blobs de su imagen del RAG que no estaban en la de v1 (lo que de verdad se carga).
import sys, json, tarfile; sys.path.insert(0, ".")
from pathlib import Path
def blobs(tar):
    with tarfile.open(tar) as t:
        return {m.name.split("/")[-1]: m.size for m in t.getmembers() if m.name.startswith("blobs/sha256/")}
a, b = blobs("fabrica/paquetes/despacho-v1/imagenes/rag.tar"), blobs("fabrica/paquetes/despacho-v2/imagenes/rag.tar")
nuevos = {k: v for k, v in b.items() if k not in a}
print(f"rag v1: {len(a)} blobs, {sum(a.values()) / 1e6:.1f} MB · rag v2: {len(b)} blobs, {sum(b.values()) / 1e6:.1f} MB")
print(f"nuevos en v2: {len(nuevos)} blobs, {sum(nuevos.values()) / 1e3:.1f} KB · las otras 5 imágenes: el mismo digest")
m1, m2 = (json.loads(Path(f"fabrica/paquetes/despacho-{v}/MANIFIESTO.json").read_text()) for v in ("v1", "v2"))
cambian = [r for r in m2["archivos"] if m1["archivos"].get(r, {}).get("sha256") != m2["archivos"][r]["sha256"]]
print(f"archivos del paquete que cambian de v1 a v2: {', '.join(cambian)}")
EOF2
paso "p5 usb v2" python mundo/usb.py copiar despacho-v2
paso "p5 rota" sh -c 'python mundo/novedades.py rota && python pipeline/empacar.py v3 --pila pila-rota | tail -1 && python mundo/usb.py copiar despacho-v3'
paso "p5 simulacro" sh -c 'time python mundo/red.py correr -- python pipeline/simulacro.py'
paso "p5 estado" python pipeline/instalar.py estado
paso "p5 sin salida v2" python pipeline/sin_salida.py
paso "p5 verificar" python verificar.py regreso instalada sin-salida

# paso 6 · la GPU
usa pipeline/variante_gpu.py
paso "p6 variante" python pipeline/variante_gpu.py --muestra rtx-2060
paso "p6 motor" sh -c 'python - <<EOF
import yaml; c = yaml.safe_load(open("pila-gpu/compose.yaml")); print(yaml.safe_dump({"motor": c["services"]["motor"]}, sort_keys=False, allow_unicode=True, width=140))
EOF'
paso "p6 otras" sh -c 'for g in t4 rtx-3060 l40s gtx-1080; do python pipeline/variante_gpu.py --muestra $g 2>&1 | head -1; done; python pipeline/variante_gpu.py --muestra rtx-2060 > /dev/null'
paso "p6 verificar" python verificar.py gpu

# todo
paso "final" python verificar.py
