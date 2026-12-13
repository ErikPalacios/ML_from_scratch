#!/usr/bin/env bash
# Prueba en tu Mac, DE VERDAD, lo que hará el Docker viejo de la Jetson con tu imagen: un Docker 20.10 (docker:20.10.21-dind, el de
# Ubuntu 18.04 tras un apt upgrade) corriendo dentro de un contenedor de tu Mac, con el daemon.json de fábrica de JetPack 4.6.1
# (mundo/daemon-json-jetpack461.json) y SIN poder llegar a nvcr.io. ≈ 3–5 min. Deja entrada/viejo.txt (REAL, «contenedor»):
#   1. docker version / info del 20.10 (Runtimes: nvidia runc, sin default-runtime)
#   2. docker load de la imagen de hoy (mac/mandar.sh --dind) y el mismo ID que en tu Mac
#   3. docker run → «### alto» código 3 (no hay GPU) · docker run --runtime nvidia → el error de un runtime que no está instalado
#   4. docker pull de tu registro sin «insecure-registries» → falla; jetson/daemon_json.py lo agrega SIN borrar el runtime
#      (corre con el Python 3.6 de la imagen), sudo pkill -SIGHUP dockerd → el pull funciona y el contenedor que corría sigue vivo
#   5. con --base <tar.gz> (mac/respaldar-base.sh): borra todo, docker load de tu copia de la base y reconstruye la imagen sin nvcr.io
#   bash mac/viejo.sh [--etiqueta <huella>] [--base ~/dojo-b5/respaldo/l4t-base-r32.7.1-arm64.tar.gz] [--contexto ~/dojo-b5/contexto]
#                     [--actualizacion <huella2>]   (después del pull: jala esa otra etiqueta del registro, la de un cambio de
#                                                    solo código: «Already exists» en todas las capas menos la del código)
# Necesita el registro arriba (bash mac/registro.sh subir). Al final quita el Docker viejo y su red (dojo-b5-viejo, dojo-b5-red).
set -uo pipefail
export LC_ALL=C.UTF-8 2>/dev/null || true
KIT="$(cd "$(dirname "$0")/.." && pwd)"
val() { grep -E "^$1=" "$KIT/caso.env" | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//'; }
NOMBRE="${DOJO_IMAGEN:-$(val IMAGEN)}"; VIEJO_IMG="$(val DOCKER_VIEJO)"; REPO="$(val IMAGEN)"; BASE="$(val BASE_IMAGEN)"
ETIQ=""; RESPALDO=""; CTX="$HOME/dojo-b5/contexto"; ACT=""
while [ $# -gt 0 ]; do case "$1" in
  --etiqueta) ETIQ="$2"; shift 2;; --base) RESPALDO="$2"; shift 2;; --contexto) CTX="$2"; shift 2;; --actualizacion) ACT="$2"; shift 2;;
  *) echo "✗ no conozco $1"; exit 2;; esac; done
[ -n "$ETIQ" ] || ETIQ="$(sed -n 's/^etiqueta .*:\([0-9a-f]\{12\}\)$/\1/p' "$KIT/entrada/construir.txt" 2>/dev/null | head -1)"
IMG="$NOMBRE:$ETIQ"
V=dojo-b5-viejo; RED=dojo-b5-red; REG=dojo-b5-registro
docker image inspect "$IMG" > /dev/null 2>&1 || { echo "✗ no existe $IMG: bash mac/construir.sh"; exit 1; }
[ "$(docker inspect -f '{{.State.Running}}' "$REG" 2>/dev/null)" = true ] || { echo "✗ el registro no está arriba: bash mac/registro.sh subir"; exit 1; }
T="$(mktemp -d)"; mkdir -p "$T/etc-docker"
limpiar() { docker rm -f -v "$V" > /dev/null 2>&1; docker network disconnect "$RED" "$REG" > /dev/null 2>&1; docker network rm "$RED" > /dev/null 2>&1; rm -rf "$T"; }
trap limpiar EXIT
cp "$KIT/mundo/daemon-json-jetpack461.json" "$T/etc-docker/daemon.json"
CAP="$KIT/entrada/viejo.txt"; mkdir -p "$KIT/entrada/anteriores"
[ -f "$CAP" ] && mv "$CAP" "$KIT/entrada/anteriores/viejo-$(date +%Y%m%d-%H%M%S).txt"
d() { docker exec "$V" docker "$@"; }
ahora() { python3 -c 'import time; print(time.time())'; }
paso() { echo "· $*" >&2; }
# De lo que imprime arranque.py, solo lo que importa aquí, sin sus «### » (si no, se confunden con las secciones de esta captura):
# gpu_ok, tensorrt_ok, NVIDIA_VISIBLE_DEVICES, huella_imagen y el código de su «### alto» (alto_codigo).
alto_de() { awk '/^### alto/{a=1; next} a && /^codigo /{print "alto_codigo", $2; a=0} /^(gpu_ok|tensorrt_ok|NVIDIA_VISIBLE|huella_imagen)/'; }
# El contexto en un .tar para el docker build del 20.10. --no-mac-metadata --no-xattrs: sin eso, el tar de macOS mete encabezados
# PaxHeader con los atributos extendidos de cada archivo y el constructor clásico del 20.10 los confunde (medido: lee un .py como
# si fuera el Dockerfile).
empacar() { ( cd "$CTX" && COPYFILE_DISABLE=1 tar --no-mac-metadata --no-xattrs -cf - $(ls -A) ); }
{
  echo "# viejo | viejo.sh v1 | $(date -Iseconds 2>/dev/null) | host $(hostname -s)"
  echo
  echo "### mac"
  echo "uname_m $(uname -m) · docker $(docker version --format '{{.Server.Version}}')"
  echo "### arrancar"
  paso "arrancando $VIEJO_IMG ($V) en la red $RED, sin nvcr.io"
  docker network create "$RED" > /dev/null; docker network connect --alias registro "$RED" "$REG"
  echo "docker run -d --privileged --name $V --network $RED --add-host nvcr.io:127.0.0.1 -v <tmp>/etc-docker:/etc/docker $VIEJO_IMG"
  for intento in 1 2; do         # (a veces el dind se cae al arrancar: se ve su log y se intenta otra vez)
    docker run -d --privileged --name "$V" --network "$RED" --add-host nvcr.io:127.0.0.1 -v "$T/etc-docker:/etc/docker" "$VIEJO_IMG" > /dev/null
    for i in $(seq 60); do d version > /dev/null 2>&1 && break; [ "$(docker inspect -f '{{.State.Running}}' "$V" 2>/dev/null)" = true ] || break; sleep 1; done
    d version > /dev/null 2>&1 && break
    echo "intento $intento: el Docker viejo no arrancó (código $(docker inspect -f '{{.State.ExitCode}}' "$V" 2>/dev/null)); su log:"
    docker logs "$V" 2>&1 | tail -5
    docker rm -f -v "$V" > /dev/null 2>&1
  done
  echo "### version"
  d version --format 'cliente {{.Client.Version}} (API {{.Client.APIVersion}}) · servidor {{.Server.Version}} (API {{.Server.APIVersion}}, {{.Server.Os}}/{{.Server.Arch}})'
  echo "### info"
  d info 2>/dev/null | grep -E "Server Version|Storage Driver|Cgroup Version|Runtimes|Default Runtime|Insecure Registries|^ +127.0.0.0" | sed 's/^ *//'
  echo "### daemon-json"
  cat "$T/etc-docker/daemon.json"
} > "$CAP" 2>&1
paso "docker load (mac/mandar.sh --dind $V)"
DOJO_IMAGEN="$NOMBRE" bash "$KIT/mac/mandar.sh" --etiqueta "$ETIQ" --dind "$V" >&2
{
  echo "### cargar"
  sed -n '/^### load/,/^### fin/p' "$KIT/entrada/mandar-dind.txt" | sed '1d;$d' | grep -v "^### alla"
  echo "### correr"
  echo "docker run --rm $IMG"
  d run --rm "$IMG" 2>&1 | alto_de; echo "codigo ${PIPESTATUS[0]}"
  echo "### runtime-nvidia"
  echo "docker run --rm --runtime nvidia $IMG"
  d run --rm --runtime nvidia "$IMG" 2>&1 | head -4; echo "codigo ${PIPESTATUS[0]}"
  echo "### sigue-vivo"
  d run -d --name sigue --entrypoint sleep "$IMG" 600 2>&1 | cut -c1-12
  paso "docker pull del registro sin insecure-registries"
  echo "### jalar-sin-insecure"
  echo "docker pull registro:5000/$REPO:$ETIQ"
  d pull "registro:5000/$REPO:$ETIQ" 2>&1 | tail -2; echo "codigo ${PIPESTATUS[0]}"
  echo "### daemon-json-agregar"
  docker run --rm -v "$T/etc-docker:/etc/docker" -v "$KIT/jetson:/j:ro" --entrypoint python3 "$IMG" /j/daemon_json.py --agregar registro:5000 2>&1 | sed -n '/^== después/,$p'
  echo "### sighup"
  echo "pkill -SIGHUP dockerd"
  docker exec "$V" pkill -HUP dockerd; echo "codigo $?"
  sleep 2
  d info 2>/dev/null | grep -A3 "Insecure Registries" | sed 's/^ *//'
  d info 2>/dev/null | grep -E "Runtimes" | sed 's/^ *//'
  echo "sigue $(d inspect -f '{{.State.Status}} desde {{.State.StartedAt}}' sigue 2>&1)"
  paso "docker pull después del SIGHUP (sin la imagen: se borra antes para que baje todo)"
  d rm -f sigue > /dev/null 2>&1; d rmi "$IMG" > /dev/null 2>&1
  echo "### jalar"
  echo "docker pull registro:5000/$REPO:$ETIQ"
  T0=$(ahora)
  d pull "registro:5000/$REPO:$ETIQ" 2>&1 | grep -vE "Waiting|Downloading|Extracting|Verifying|Pulling fs layer"; echo "codigo ${PIPESTATUS[0]}"
  T1=$(ahora)
  echo "segundos $(python3 -c "print(round($T1 - $T0, 2))")"
  echo "id $(d image inspect --format '{{.Id}}' "registro:5000/$REPO:$ETIQ" 2>&1)"
  if [ -n "$ACT" ]; then
    echo "### actualizar"
    echo "docker pull registro:5000/$REPO:$ACT"
    T0=$(ahora)
    d pull "registro:5000/$REPO:$ACT" 2>&1 | grep -vE "Waiting|Downloading|Extracting|Verifying|Pulling fs layer"; echo "codigo ${PIPESTATUS[0]}"
    T1=$(ahora)
    echo "segundos $(python3 -c "print(round($T1 - $T0, 2))")"
  fi
} >> "$CAP" 2>&1
if [ -n "$RESPALDO" ]; then
  paso "la base desde tu copia ($RESPALDO) y reconstruir sin nvcr.io (≈ 1–2 min: apt y pip sí bajan de internet)"
  [ -d "$CTX" ] || { echo "✗ no está el contexto $CTX: bash mac/contexto.sh"; exit 1; }
  {
    echo "### base"
    d rmi -f $(d images -q) > /dev/null 2>&1; d image prune -af > /dev/null 2>&1
    echo "imagenes_antes $(d images -q | wc -l | tr -d ' ')"
    echo "gunzip -c $(basename "$RESPALDO") | docker load"
    gunzip -c "$RESPALDO" | docker exec -i "$V" docker load 2>&1
    d images --no-trunc --format 'base {{.Repository}}:{{.Tag}} {{.ID}}'
    echo "### construir-por-digest"
    echo "docker build (FROM $BASE@sha256:…, el ARG BASE de siempre)"
    empacar | docker exec -i "$V" docker build -f Dockerfile -q -t "dojo-b5-restaurada:digest" - 2>&1 | tail -3; echo "codigo ${PIPESTATUS[1]}"
    echo "### construir-por-tag"
    echo "docker build --build-arg BASE=$BASE"
    T0=$(ahora)
    empacar | docker exec -i "$V" docker build -f Dockerfile --build-arg "BASE=$BASE" -t "$NOMBRE:restaurada" - 2>&1 \
      | grep -E "^Step 1/|^ ---> [0-9a-f]+$|Pulling|Successfully|error" | head -6; echo "codigo ${PIPESTATUS[1]}"
    T1=$(ahora)
    echo "segundos $(python3 -c "print(round($T1 - $T0, 2))")"
    echo "### restaurada"
    d run --rm "$NOMBRE:restaurada" 2>&1 | alto_de; echo "codigo ${PIPESTATUS[0]}"
    d history --no-trunc --format '{{.ID}}' "$NOMBRE:restaurada" | grep -c . | sed 's/^/capas_historia /'
    d image inspect --format 'base_id {{index .Config.Labels "org.opencontainers.image.base.digest"}} · arquitectura {{.Architecture}} · bytes {{.Size}}' "$NOMBRE:restaurada"
  } >> "$CAP" 2>&1
fi
echo "### fin" >> "$CAP"
grep -E "^(servidor|cliente|Runtimes|codigo|segundos|igual|sigue|base )" "$CAP" | head -30
echo "✓ entrada/viejo.txt"
