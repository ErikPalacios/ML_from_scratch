#!/usr/bin/env bash
# Corre la banda en su contenedor, en la Jetson: el docker run completo de la estación 5, y deja su captura.
#   bash ~/dojo/contenedor/correr.sh [--nombre correr] [--segundos 60] [--memoria MB] [--fuente camara|video] [--solo-engine]
#                                    [--sin-runtime] [--sin-volumen] [--medir] [--etiqueta <huella>]
# Deja ~/dojo/contenedor/capturas/<nombre>.txt: el comando, todo lo que dice arranque.py (la GPU, el contrato, el engine: lo
# construye en el volumen o lo reusa) y la banda (camara.py de la estación 3), y al final el código de salida, si el kernel lo
# mató por memoria (OOMKilled), los segundos, lo que hay en el volumen y, con --medir, la memoria (muestrear.py).
# Lo que pone y por qué:
#   --runtime nvidia                   el runtime de NVIDIA monta CUDA, TensorRT, GStreamer de NVIDIA y los /dev de la GPU desde la
#                                      Jetson (los .csv de /etc/nvidia-container-runtime/host-files-for-container.d/)
#   -v dojo-motores:/motores           el volumen de los engines: el primer arranque construye, los demás reusan
#   -v /tmp/argus_socket:…  --ipc=host --cap-add SYS_PTRACE   la cámara CSI: el socket de nvargus-daemon (el ejemplo de NVIDIA)
#   --network host                     la red de la Jetson tal cual (sin puertos que mapear)
#   --init                             un proceso pequeño (tini) como PID 1: reenvía señales y recoge procesos huérfanos
#   -e DOJO_TARJETA, -v /etc/nv_tegra_release:ro   el modelo de la tarjeta y la versión de L4T (Docker esconde /proc/device-tree)
#   --memory MB                        el límite de memoria del contenedor (cgroup); sin él, sin límite
# La política de reinicio (--restart) es de la estación 6. Para probar en la Mac: DOJO_RUNTIME= (sin runtime) y DOJO_DOCKER_EXTRA.
set -uo pipefail
export LC_ALL=C.UTF-8 2>/dev/null || true
AQUI="$(cd "$(dirname "$0")" && pwd)"
val() { grep -E "^$1=" "$AQUI/caso.env" | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//'; }
NOMBRE_IMG="${DOJO_IMAGEN:-$(val IMAGEN)}"; CONT="$(val CONTENEDOR)"; VOL="$(val VOLUMEN)"
RUNTIME="${DOJO_RUNTIME-nvidia}"
SINRT=""; NOMBRE=correr; SEG="$(val SEGUNDOS_BANDA)"; MEM=""; FUENTE=camara; SOLO=""; SINVOL=""; MEDIR=""; ETIQ=""
while [ $# -gt 0 ]; do case "$1" in
  --nombre) NOMBRE="$2"; shift 2;; --segundos) SEG="$2"; shift 2;; --memoria) MEM="$2"; shift 2;;
  --fuente) FUENTE="$2"; shift 2;; --solo-engine) SOLO=1; shift;; --sin-runtime) RUNTIME=""; SINRT=1; shift;;
  --sin-volumen) SINVOL=1; shift;; --medir) MEDIR=1; shift;; --etiqueta) ETIQ="$2"; shift 2;;
  *) echo "✗ no conozco $1"; exit 2;; esac; done
[ -n "$ETIQ" ] || ETIQ="$(docker images "$NOMBRE_IMG" --format '{{.Tag}}' 2>/dev/null | grep -E '^[0-9a-f]{12}$' | head -1)"
[ -n "$ETIQ" ] || { echo "✗ no hay ninguna imagen $NOMBRE_IMG:<huella> en este Docker: mándala (mac/mandar.sh) o jálala (jalar.sh)"; exit 1; }
IMG="$NOMBRE_IMG:$ETIQ"
mkdir -p "$AQUI/capturas"
SAL="$AQUI/capturas/$NOMBRE.txt"
ARGS=(--name "$CONT" --init --network host -v "$AQUI/capturas:/capturas")
[ -n "$RUNTIME" ] && ARGS+=(--runtime "$RUNTIME")
[ -z "$SINVOL" ] && ARGS+=(-v "$VOL:/motores")
[ -S /tmp/argus_socket ] && ARGS+=(-v /tmp/argus_socket:/tmp/argus_socket --ipc=host --cap-add SYS_PTRACE)
[ -f /etc/nv_tegra_release ] && ARGS+=(-v /etc/nv_tegra_release:/etc/nv_tegra_release:ro)
TARJETA="$( (tr -d '\0' < /proc/device-tree/model) 2>/dev/null )"
[ -n "$TARJETA" ] && ARGS+=(-e "DOJO_TARJETA=$TARJETA")
[ -n "$MEM" ] && ARGS+=(--memory "${MEM}m")
[ "$FUENTE" = video ] && [ -d "$HOME/dojo/camara/video" ] && ARGS+=(-v "$HOME/dojo/camara/video:/video:ro")
# shellcheck disable=SC2206
[ -n "${DOJO_DOCKER_EXTRA:-}" ] && [ -z "$SINRT" ] && ARGS+=($DOJO_DOCKER_EXTRA)   # (lo que monta el runtime, en la prueba)
DESPUES=(--fuente "$FUENTE" --segundos "$SEG")
[ -n "$SOLO" ] && DESPUES=(--solo-engine)
ahora() { python3 -c 'import time; print(time.time())'; }
docker rm -f "$CONT" > /dev/null 2>&1
F="$AQUI/capturas/correr-$FUENTE-$(val PRE_BANDA)-contenedor.txt"   # la que deja camara.py dentro
rm -f "$F"
{
  echo "# correr | correr.sh v1 | $NOMBRE | $(date -Iseconds 2>/dev/null || date +%Y-%m-%dT%H:%M:%S%z) | host $(hostname)"
  echo
  echo "### comando"
  echo "docker run $(printf '%q ' "${ARGS[@]}")$IMG ${DESPUES[*]}"
} > "$SAL"
T0=$(ahora)
CID="$(docker run -d "${ARGS[@]}" "$IMG" "${DESPUES[@]}" 2>> "$SAL")"
RC_RUN=$?
if [ $RC_RUN -ne 0 ] || [ -z "$CID" ]; then
  T1=$(ahora)
  { echo "### docker"; echo "codigo $RC_RUN"; echo "oom no"; echo "segundos $(python3 -c "print(round($T1 - $T0, 2))")"; echo "### fin"; } >> "$SAL"
  echo "✗ docker run no arrancó (código $RC_RUN): mira $SAL"; tail -5 "$SAL"; exit 1
fi
MEMF="$(mktemp)"
if [ -n "$MEDIR" ]; then python3 "$AQUI/muestrear.py" --contenedor "$CID" --salida "$MEMF" & PM=$!; fi
docker logs -f "$CID" >> "$SAL" 2>&1
RC="$(docker wait "$CID")"
T1=$(ahora)
if [ -n "$MEDIR" ]; then kill -TERM "$PM" 2>/dev/null; wait "$PM" 2>/dev/null; fi
{
  echo "### docker"
  echo "codigo $RC"
  echo "oom $(docker inspect -f '{{if .State.OOMKilled}}si{{else}}no{{end}}' "$CID")"
  echo "segundos $(python3 -c "print(round($T1 - $T0, 2))")"
  echo "imagen $(docker image inspect -f '{{.Id}}' "$IMG")"
  echo "etiqueta $IMG"
  echo "runtime ${RUNTIME:-runc}"
  echo "memoria ${MEM:-sin límite}"
  if [ -z "$SINVOL" ]; then
    echo "volumen $VOL $(docker run --rm --entrypoint sh -v "$VOL:/m" "$IMG" -c 'ls /m | tr "\n" " "' 2>/dev/null)"
  else echo "volumen ninguno"; fi
  if [ -n "$MEDIR" ]; then echo "### memoria"; cat "$MEMF"; fi
  if [ -z "$SOLO" ] && [ -f "$F" ]; then echo "### camara"; sed -n '/^### resumen/,/^### /p' "$F" | grep -v "^### "; fi
  echo "### fin"
} >> "$SAL" 2>&1
rm -f "$MEMF"
docker rm "$CID" > /dev/null 2>&1
grep -E "^(engine |s_construir|s_arranque|codigo|oom|fps_punta|cgroup_pico_mb)" "$SAL" | tr '\n' ' '; echo
echo "→ $SAL"
[ "$RC" = 0 ]
