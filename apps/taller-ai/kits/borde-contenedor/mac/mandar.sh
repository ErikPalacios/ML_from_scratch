#!/usr/bin/env bash
# Manda la imagen a la Jetson SIN registro: docker save (un .tar con todas las capas) | gzip -1 | ssh | gunzip | docker load.
# Para la primera Jetson, o una bodega sin red entre la Mac y las bandas (con el .tar.gz en una USB es lo mismo). Minutos.
#   bash mac/mandar.sh [--etiqueta <huella>]            a jetson-dojo (HOST_SSH de caso.env); deja entrada/mandar.txt
#   bash mac/mandar.sh --dind <contenedor> […]          a un Docker 20.10 dentro de tu Mac (lo usa mac/viejo.sh)
# ¿Llegó completa? gzip trae su suma de verificación (gunzip falla si se corrompe) y docker load revisa el sha256 de cada capa
# contra el config de la imagen; al final se compara el ID de la imagen allá (el sha256 de su config) con el de imagen.json.
set -uo pipefail
export LC_ALL=C.UTF-8 2>/dev/null || true
KIT="$(cd "$(dirname "$0")/.." && pwd)"
val() { grep -E "^$1=" "$KIT/caso.env" | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//'; }
NOMBRE="${DOJO_IMAGEN:-$(val IMAGEN)}"; PLAT="$(val PLATAFORMA)"; HOST="$(val HOST_SSH)"
ETIQ=""; DIND=""
while [ $# -gt 0 ]; do case "$1" in --etiqueta) ETIQ="$2"; shift 2;; --dind) DIND="$2"; shift 2;; *) echo "✗ no conozco $1"; exit 2;; esac; done
[ -n "$ETIQ" ] || ETIQ="$(sed -n 's/^etiqueta .*:\([0-9a-f]\{12\}\)$/\1/p' "$KIT/entrada/construir.txt" 2>/dev/null | head -1)"
IMG="$NOMBRE:$ETIQ"
docker image inspect "$IMG" > /dev/null 2>&1 || { echo "✗ no existe $IMG en tu Docker: bash mac/construir.sh"; exit 1; }
ESPERADO="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["imagen"].get("config_id", ""))' "$KIT/entrada/imagen.json" 2>/dev/null)"
if [ -n "$DIND" ]; then alla() { docker exec -i "$DIND" sh -c "$1"; }; DONDE="contenedor $DIND"; NOMBRE_CAP=mandar-dind
else alla() { ssh "$HOST" "$1"; }; DONDE="jetson $HOST"; NOMBRE_CAP=mandar; fi
CAP="$KIT/entrada/$NOMBRE_CAP.txt"
mkdir -p "$KIT/entrada/anteriores"
[ -f "$CAP" ] && mv "$CAP" "$KIT/entrada/anteriores/$NOMBRE_CAP-$(date +%Y%m%d-%H%M%S).txt"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
ahora() { python3 -c 'import time; print(time.time())'; }
{
  echo "# mandar | mandar.sh v1 | $(date -Iseconds 2>/dev/null) | host $(hostname -s)"
  echo
  echo "### destino"
  echo "$DONDE"
  alla 'docker version --format "docker {{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}"; df -h / | tail -1' 2>&1
  echo "### comando"
  echo "docker save --platform $PLAT $IMG | gzip -1 | $( [ -n "$DIND" ] && echo "docker exec -i $DIND sh -c" || echo "ssh $HOST") 'gunzip | docker load'"
  echo "### load"
  T0=$(ahora)
  docker save --platform "$PLAT" "$IMG" | gzip -1 | tee >(wc -c | tr -d ' ' > "$T/bytes") | alla 'gunzip | docker load' 2>&1
  echo "codigo $?"
  T1=$(ahora)
  sleep 0.2
  echo "bytes_gz $(cat "$T/bytes")"
  echo "segundos $(python3 -c "print(round($T1 - $T0, 2))")"
  echo "mb_s $(python3 -c "print(round($(cat "$T/bytes") / 1e6 / max($T1 - $T0, 0.01), 1))")"
  echo "### alla"
  ID="$(alla "docker image inspect --format '{{.Id}}' $IMG" 2>&1)"
  alla "docker image inspect --format 'id {{.Id}}{{\"\\n\"}}arquitectura {{.Os}}/{{.Architecture}}{{\"\\n\"}}bytes {{.Size}}' $IMG" 2>&1
  echo "esperado $ESPERADO"
  [ -n "$ESPERADO" ] && [ "$ID" = "$ESPERADO" ] && echo "igual si" || echo "igual no"
  echo "### fin"
} > "$CAP" 2>&1
grep -E "^(codigo|bytes_gz|segundos|mb_s|igual)" "$CAP" | tr '\n' ' '; echo
grep -q "^igual si" "$CAP" && echo "✓ $IMG allá ($DONDE) · entrada/$NOMBRE_CAP.txt" || { echo "✗ no llegó igual: mira entrada/$NOMBRE_CAP.txt"; exit 1; }
