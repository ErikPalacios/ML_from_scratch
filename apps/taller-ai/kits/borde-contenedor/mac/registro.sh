#!/usr/bin/env bash
# Tu registro de imágenes (registry) en la Mac: el servidor de la bodega del que diez Jetson jalan la misma imagen, y de cada
# actualización solo bajan las capas que cambiaron. Es la imagen oficial registry:3 en el puerto 5005 de tu Mac (el 5000 lo usa
# AirPlay), sin TLS: solo en tu red local. Sus capas quedan en el volumen dojo-b5-registro.
#   bash mac/registro.sh subir [--etiqueta <huella>]   arranca el registro si no está, docker push y deja entrada/registro.txt (REAL)
#   bash mac/registro.sh ver                           qué guarda (el catálogo y las etiquetas)
#   bash mac/registro.sh parar                         lo detiene y lo quita (el volumen con las capas se queda)
# Tu Mac empuja a localhost:5005 sin configurar nada (Docker trata 127.0.0.0/8 como «inseguro permitido»); la Jetson jala de
# <ip-de-tu-mac>:5005 y SÍ necesita «insecure-registries» en su daemon.json (jetson/daemon_json.py lo agrega sin borrar el runtime).
set -uo pipefail
export LC_ALL=C.UTF-8 2>/dev/null || true
KIT="$(cd "$(dirname "$0")/.." && pwd)"
val() { grep -E "^$1=" "$KIT/caso.env" | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//'; }
NOMBRE="${DOJO_IMAGEN:-$(val IMAGEN)}"; PUERTO="$(val REGISTRO_PUERTO)"; REG_IMG="$(val REGISTRO_IMAGEN)"
REG=dojo-b5-registro
ACCION="${1:-}"; shift || true
ETIQ=""
while [ $# -gt 0 ]; do case "$1" in --etiqueta) ETIQ="$2"; shift 2;; *) echo "✗ no conozco $1"; exit 2;; esac; done
[ -n "$ETIQ" ] || ETIQ="$(sed -n 's/^etiqueta .*:\([0-9a-f]\{12\}\)$/\1/p' "$KIT/entrada/construir.txt" 2>/dev/null | head -1)"
REPO="$(val IMAGEN)"            # el nombre dentro del registro (dojo/banda), aunque en tu Mac la imagen se llame distinto
arrancar() {
  if [ "$(docker inspect -f '{{.State.Running}}' "$REG" 2>/dev/null)" != true ]; then
    docker rm -f "$REG" > /dev/null 2>&1
    docker run -d --name "$REG" -p "$PUERTO:5000" -v dojo-b5-registro:/var/lib/registry "$REG_IMG" > /dev/null || exit 1
    for i in 1 2 3 4 5 6 7 8 9 10; do curl -fs "http://localhost:$PUERTO/v2/" > /dev/null && break; sleep 0.5; done
  fi
}
catalogo() {
  echo "catalogo $(curl -fs "http://localhost:$PUERTO/v2/_catalog")"
  echo "etiquetas $(curl -fs "http://localhost:$PUERTO/v2/$REPO/tags/list")"
}
case "$ACCION" in
  ver) arrancar; catalogo ;;
  parar) docker rm -f "$REG" > /dev/null 2>&1; echo "✓ registro detenido (las capas siguen en el volumen dojo-b5-registro)" ;;
  subir)
    [ -n "$ETIQ" ] || { echo "✗ no sé qué imagen: bash mac/construir.sh antes (o --etiqueta)"; exit 1; }
    docker image inspect "$NOMBRE:$ETIQ" > /dev/null 2>&1 || { echo "✗ no existe $NOMBRE:$ETIQ"; exit 1; }
    mkdir -p "$KIT/entrada/anteriores"
    CAP="$KIT/entrada/registro.txt"
    [ -f "$CAP" ] && mv "$CAP" "$KIT/entrada/anteriores/registro-$(date +%Y%m%d-%H%M%S).txt"
    arrancar
    DEST="localhost:$PUERTO/$REPO:$ETIQ"
    IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || echo '<ip-de-tu-mac>')"
    {
      echo "# registro | registro.sh v1 | $(date -Iseconds 2>/dev/null) | host $(hostname -s)"
      echo
      echo "### registro"
      echo "imagen $REG_IMG ($(docker image inspect -f '{{index .RepoDigests 0}}' "$REG_IMG" 2>/dev/null))"
      echo "version $(docker exec "$REG" registry --version 2>/dev/null)"
      echo "puerto $PUERTO"
      echo "### push"
      echo "docker push $DEST"
      T0=$(python3 -c 'import time; print(time.time())')
      docker tag "$NOMBRE:$ETIQ" "$DEST"
      docker push "$DEST" 2>&1 | grep -vE "Preparing|Waiting|Pushing \[" ; echo "codigo ${PIPESTATUS[0]}"
      T1=$(python3 -c 'import time; print(time.time())')
      echo "segundos $(python3 -c "print(round($T1 - $T0, 2))")"
      echo "### catalogo"
      catalogo
      echo "manifiesto $(curl -fs -H 'Accept: application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json, application/vnd.oci.image.index.v1+json' "http://localhost:$PUERTO/v2/$REPO/manifests/$ETIQ" | python3 -c 'import json,sys; m=json.load(sys.stdin); c=m.get("layers") or []; print("{} · {} capas · {} bytes comprimidos".format(m.get("mediaType"), len(c), sum(x["size"] for x in c)))')"
      echo "### jetson"
      echo "ip_mac $IP"
      echo "en la Jetson: sudo python3 ~/dojo/contenedor/daemon_json.py --agregar $IP:$PUERTO && sudo pkill -SIGHUP dockerd"
      echo "              bash ~/dojo/contenedor/jalar.sh $IP:$PUERTO/$REPO:$ETIQ"
      echo "### fin"
    } > "$CAP" 2>&1
    grep -E "^(codigo|segundos|manifiesto|etiquetas)" "$CAP"
    sed -n '/^### jetson/,/^### fin/p' "$CAP" | sed '1d;$d'
    grep -q "^codigo 0" "$CAP" && echo "✓ entrada/registro.txt" || { echo "✗ el push falló: mira entrada/registro.txt"; exit 1; } ;;
  *) echo "uso: bash mac/registro.sh subir|ver|parar [--etiqueta <huella>]"; exit 2 ;;
esac
