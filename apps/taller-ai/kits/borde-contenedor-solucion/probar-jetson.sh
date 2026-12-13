#!/usr/bin/env bash
# Prueba de verdad, en esta Mac (Apple Silicon, arm64 como la Jetson), todo lo que la estación 5 puede probar sin la Jetson, y
# guarda lo que sale como REAL:
#   1. mac/contexto.sh y mac/construir.sh --sin-cache: la imagen desde cero (buildx, linux/arm64, sin emular); y el contraste
#      --plataforma linux/amd64 (l4t-base solo existe para arm64: buildx avisa «InvalidBaseImagePlatform», usa la base arm64 y
#      etiqueta el resultado como amd64; por dentro sus binarios siguen siendo aarch64)
#   2. una actualización de solo código (otra línea en arranque.py): construir otra vez (caché) y el push que solo manda una capa;
#      y el experimento del orden de capas (el código ANTES del modelo: el push vuelve a mandar el modelo)
#   3. mac/inspeccionar.sh: imagen.json, el «### alto» de la Mac (código 3) y --runtime nvidia (código 125)
#   4. mac/respaldar-base.sh, mac/registro.sh subir, mac/viejo.sh (Docker 20.10.21: load, run, --runtime nvidia, pull con y sin
#      insecure-registries, SIGHUP, la actualización, la base desde la copia y reconstruir sin nvcr.io)
#   5. los scripts de jetson/ con una Jetson falsa (falsa/hacer.sh: libcudart y tensorrt de mentira, NADA medido): arranques.sh
#      (construye el engine en el volumen y lo reusa) y sobrecosto.sh; sus capturas son las PLANTILLAS de las muestras
#      (falsa/plantillas/: la forma exacta, los números los pone hacer_muestras.py)
#   6. Python 3.6 (el de la imagen) compila arranque.py y jetson/*.py; daemon_json.py fusiona el daemon.json de fábrica
# Las capturas REALES de la Mac quedan en reales/ (hacer_muestras.py las copia a mundo/muestras/laboratorio/).
#   bash probar-jetson.sh <carpeta-vacía> <carpeta de la estación 4 de «Tu GPU en casa» (con modelo/)>     # ≈ 5 min
# Nombres de Docker con el prefijo dojo-b5- (imagen dojo-b5-banda, volumen dojo-b5-motores, contenedores dojo-b5-*). Al final
# quita el registro, su volumen y el de los engines. Si docker se cuelga con el credential helper:
#   DOCKER_CONFIG=<carpeta con un config.json que diga {}> bash probar-jetson.sh …
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$(cd "$SOL/../borde-contenedor" && pwd)"
D="${1:?uso: bash probar-jetson.sh <carpeta-vacía> <carpeta de A4>}"; LOG="$D.log"
A4="$(cd "${2:?uso: bash probar-jetson.sh <carpeta-vacía> <carpeta de A4>}" && pwd)"
rm -rf "$D"; mkdir -p "$D"; D="$(cd "$D" && pwd)"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | sed -u 's/^### /  ### /' | tee -a "$LOG"; echo >> "$LOG"; }
export DOJO_IMAGEN=dojo-b5-banda
(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline --exclude ./entrada -cf - .) | (mkdir -p "$D/kit" && cd "$D/kit" && tar -xf -)
mkdir -p "$D/kit/entrada/estacion4"; cp "$KIT/entrada/estacion4/decision.json" "$D/kit/entrada/estacion4/"
cp -R "$SOL/pipeline" "$D/kit/pipeline"
cd "$D/kit" || exit 1
CTX="$D/contexto"
paso "mac versiones" sh -c 'echo "uname -m: $(uname -m) · macOS $(sw_vers -productVersion)"; docker version --format "docker {{.Client.Version}} / {{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}"; docker buildx version; docker buildx inspect | grep -E "^(Name|Driver|Platforms)" | cut -c1-110'
paso "contexto" bash mac/contexto.sh "$A4" --salida "$CTX"
paso "construir sin cache" sh -c 'bash mac/construir.sh --sin-cache --salida construir-sin-cache --contexto "$0" && sed -n "/^### segundos/,/^### fin/p" entrada/construir-sin-cache.txt' "$CTX"
# y otra vez con la caché, como la persona la segunda vez: así la imagen y la actualización salen de las MISMAS capas en caché
# (una construcción --no-cache deja capas nuevas de apt y pip, y la siguiente con caché puede tomar las de antes)
paso "construir" sh -c 'bash mac/construir.sh --contexto "$0" && grep -c CACHED entrada/construir.txt | sed "s/$/ pasos de la caché/" && sed -n "/^### segundos/,/^### fin/p" entrada/construir.txt' "$CTX"
H="$(cat "$CTX/HUELLA")"
paso "construir amd64" sh -c 'bash mac/construir.sh --plataforma linux/amd64 --contexto "$0"; sed -n "/^### codigo/,/^### segundos/p" entrada/construir-amd64.txt; grep -m1 "InvalidBaseImagePlatform" entrada/construir-amd64.txt | cut -c1-220; docker run --rm --platform linux/amd64 --entrypoint uname "dojo-b5-banda:$1-amd64" -m | sed "s/^/uname -m dentro de la «amd64»: /"' "$CTX" "$H"
# una actualización de solo código: la misma imagen con una línea más en arranque.py (su HUELLA cambia)
CTX2="$D/contexto-actualizacion"; cp -R "$CTX" "$CTX2"
# (con la fecha: si la línea fuera siempre la misma, la caché ya tendría ESA imagen entera, montada sobre las capas de apt y pip
# de una corrida anterior, y el push mandaría esas capas también)
echo "# (actualización de prueba de probar-jetson.sh, $(date -u +%Y-%m-%dT%H:%M:%SZ))" >> "$CTX2/arranque.py"
python3 - "$CTX2" <<'PY'
import hashlib, os, sys
from pathlib import Path
c = Path(sys.argv[1]); os.utime(c / "arranque.py", (1767247200, 1767247200))
filas = sorted(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(c)}" for p in c.rglob("*") if p.is_file() and p.name != "HUELLA")
(c / "HUELLA").write_text(hashlib.sha256("\n".join(filas).encode() + b"\n").hexdigest()[:12] + "\n")
PY
H2="$(cat "$CTX2/HUELLA")"
paso "inspeccionar" bash mac/inspeccionar.sh --etiqueta "$H"
paso "respaldar base" bash mac/respaldar-base.sh --salida "$D/respaldo"
paso "registro limpio" sh -c 'bash mac/registro.sh parar > /dev/null 2>&1; docker volume rm dojo-b5-registro > /dev/null 2>&1; docker volume ls -q | grep -c "^dojo-b5-registro$" | sed "s/^/volúmenes dojo-b5-registro: /"'
paso "registro subir" bash mac/registro.sh subir --etiqueta "$H"
cp entrada/registro.txt "$D/registro-primero.txt"
paso "actualizacion construir" sh -c 'bash mac/construir.sh --contexto "$0" --salida construir-actualizacion && sed -n "/^### segundos/,/^### fin/p" entrada/construir-actualizacion.txt; grep -E "CACHED|DONE" entrada/construir-actualizacion.txt | grep -c CACHED | sed "s/$/ pasos de la caché/"' "$CTX2"
paso "actualizacion registro" sh -c 'bash mac/registro.sh subir --etiqueta "$0" > /dev/null; grep -cE "Layer already exists" entrada/registro.txt | sed "s/$/ capas ya estaban/"; grep -E "Pushed" entrada/registro.txt' "$H2"
mv entrada/registro.txt entrada/registro-actualizacion.txt; cp "$D/registro-primero.txt" entrada/registro.txt
# el orden de capas: el código ANTES del modelo, y un cambio de código
paso "orden de capas" sh -c '
  C="$0"; X="$1"; cp -R "$C" "$X"; cd "$X"
  python3 -c "from pathlib import Path; p=Path(\"Dockerfile\"); s=p.read_text(); m=\"COPY modelo/ /opt/dojo/modelo/\n\"; c=\"COPY caso.env contrato.json HUELLA arranque.py /opt/dojo/\n\"; p.write_text(s.replace(m, \"\").replace(c, c + m))"
  grep -n "^COPY" Dockerfile
  docker buildx build -q --platform linux/arm64 --provenance=false --sbom=false --load -t localhost:5005/dojo-b5/orden:1 . > /dev/null && docker push -q localhost:5005/dojo-b5/orden:1 > /dev/null
  echo "# cambio" >> arranque.py; touch -t 202601010000 arranque.py
  docker buildx build -q --platform linux/arm64 --provenance=false --sbom=false --load -t localhost:5005/dojo-b5/orden:2 . > /dev/null && docker push localhost:5005/dojo-b5/orden:2 2>&1 | grep -E "Pushed"
  curl -fs -H "Accept: application/vnd.docker.distribution.manifest.v2+json" http://localhost:5005/v2/dojo-b5/orden/manifests/2 | python3 -c "import json,sys; [print(\"capa\", l[\"digest\"][7:19], l[\"size\"], \"bytes comprimidos\") for l in json.load(sys.stdin)[\"layers\"][-4:]]"
  docker rmi localhost:5005/dojo-b5/orden:1 localhost:5005/dojo-b5/orden:2 > /dev/null' "$CTX" "$D/contexto-orden"
paso "viejo" bash mac/viejo.sh --etiqueta "$H" --base "$D/respaldo/l4t-base-r32.7.1-arm64.tar.gz" --contexto "$CTX" --actualizacion "$H2"
paso "viejo resumen" sh -c 'sed -n "/^### version/,/^### daemon-json/p;/^### cargar/,/^### jalar\$/p" entrada/viejo.txt | grep -vE "^[0-9a-f]{12}: "; sed -n "/^### actualizar/,\$p" entrada/viejo.txt | grep -vE "^[0-9a-f]{12}: (Already|Pull)"; grep -cE "^[0-9a-f]{12}: Already exists" entrada/viejo.txt | sed "s/$/ capas «Already exists» en la actualización/"'
# Python 3.6: el de la imagen (Ubuntu 18.04 de l4t-base)
paso "py36" docker run --rm -v "$D/kit/jetson:/j:ro" -v "$D/kit/imagen:/i:ro" --entrypoint sh "dojo-b5-banda:$H" -c \
  'python3 --version; for f in /i/arranque.py /j/*.py; do python3 -c "import sys; compile(open(sys.argv[1], encoding=\"utf-8\").read(), sys.argv[1], \"exec\")" "$f" && echo "$f: compila en 3.6"; done
   mkdir -p /tmp/e && cp /dev/null /tmp/e/x; python3 - <<PY
import json; open("/tmp/e/daemon.json", "w").write(json.dumps({"runtimes": {"nvidia": {"path": "nvidia-container-runtime", "runtimeArgs": []}}}))
PY
   python3 /j/daemon_json.py --archivo /tmp/e/daemon.json --agregar 192.168.1.20:5005 | tail -2
   python3 /j/daemon_json.py --archivo /tmp/e/daemon.json --ver | tail -1; ls /tmp/e | tr "\n" " "; echo
   printf "{\"runtimes\": " > /tmp/e/roto.json; python3 /j/daemon_json.py --archivo /tmp/e/roto.json --agregar 1.2.3.4:5005; echo "rc $? (JSON roto: no lo toca)"'
# La Jetson falsa: los scripts de jetson/ de verdad, con una GPU de mentira (sus números NO son mediciones)
F="$D/falsa"
paso "falsa hacer" bash "$SOL/falsa/hacer.sh" "$F"
paso "falsa llevar" bash mac/llevar.sh --local "$D/dojo"
C="$D/dojo/contenedor"
sed -i '' 's/^VOLUMEN=.*/VOLUMEN=dojo-b5-motores/; s/^CONTENEDOR=.*/CONTENEDOR=dojo-b5-banda/' "$C/caso.env"
X="-v $F/lib/libcudart.so.10.2:/usr/local/cuda-10.2/targets/aarch64-linux/lib/libcudart.so.10.2:ro -v $F/tensorrt:/usr/lib/python3.6/dist-packages/tensorrt:ro -e DOJO_GST=software -e DOJO_TARJETA=Falsa"
for d in nvhost-ctrl-gpu nvhost-gpu nvhost-as-gpu nvmap; do X="$X -v $F/dev/$d:/dev/$d"; done
export DOJO_RUNTIME= DOJO_DOCKER_EXTRA="$X"
paso "falsa arranques" bash "$C/arranques.sh" --segundos 4
paso "falsa arranques resumen" sh -c 'for n in arranque-1 arranque-2 arranque-sin-runtime; do echo "== $n"; grep -E "^(estado|engine |s_construir|s_arranque|codigo|oom|volumen|en_el_volumen)" "$0/capturas/$n.txt"; done' "$C"
E="$(docker run --rm --entrypoint sh -v dojo-b5-motores:/m "dojo-b5-banda:$H" -c 'ls /m/ | grep "[.]engine$"' | head -1)"; E="/motores/${E%.engine}"
export DOJO_FUERA_CMD="docker run --rm $X -v $C/capturas:/capturas -v dojo-b5-motores:/motores --entrypoint python3 dojo-b5-banda:$H /opt/dojo/camara/camara.py --fuente camara --pre vic --orden Milk --lector tubo --segundos 4 --engine $E.engine --decision $E.json --labels /opt/dojo/modelo/labels.json --salida /capturas/correr-fuera.txt"
paso "falsa sobrecosto" bash "$C/sobrecosto.sh" --segundos 4 --memoria 1536
unset DOJO_RUNTIME DOJO_DOCKER_EXTRA DOJO_FUERA_CMD
paso "plantillas" sh -c 'mkdir -p "$1/falsa/plantillas"; for n in arranque-1 arranque-2 arranque-sin-runtime sobrecosto sobrecosto-dentro; do cp "$0/capturas/$n.txt" "$1/falsa/plantillas/"; done; ls "$1/falsa/plantillas"' "$C" "$SOL"
paso "reales" sh -c 'mkdir -p "$0/reales"; rm -f "$0/reales/"*; cp entrada/construir.txt entrada/construir-sin-cache.txt entrada/construir-amd64.txt entrada/construir-actualizacion.txt entrada/imagen.json entrada/mac-arranque.txt entrada/mac-runtime.txt entrada/respaldo.txt entrada/registro.txt entrada/registro-actualizacion.txt entrada/viejo.txt entrada/mandar-dind.txt "$0/reales/"; ls "$0/reales" | tr "\n" " "' "$SOL"
paso "limpiar" sh -c 'bash mac/registro.sh parar; docker volume rm dojo-b5-registro dojo-b5-motores > /dev/null && echo "volúmenes dojo-b5-registro y dojo-b5-motores fuera"; docker ps -a --format "{{.Names}}" | grep "^dojo-b5-" || echo "ningún contenedor dojo-b5-"'
echo "listo: $LOG"
