#!/usr/bin/env bash
# Guarda tu copia de la imagen base (l4t-base r32.7.1, la de JetPack 4.6.1) en tu Mac, por si NVIDIA la quita de nvcr.io algún día:
# JetPack 4 ya no tiene soporte y r32.7.1 es la última l4t-base de R32. ≈ 1 min, ≈ 250 MB. Deja:
#   ~/dojo-b5/respaldo/l4t-base-r32.7.1-arm64.tar.gz   (docker save | gzip -1)
#   ~/dojo-b5/respaldo/l4t-base-r32.7.1-arm64.tar.gz.sha256
#   entrada/respaldo.txt                                (REAL: digest, ID del config, bytes, segundos)
#   bash mac/respaldar-base.sh [--salida DIR]
# Para usarla (en tu Mac o en un Docker 20.10): gunzip -c <tar.gz> | docker load, y construir con
#   --build-arg BASE=nvcr.io/nvidia/l4t-base:r32.7.1     (por tag: después de docker load la imagen no trae su digest del registro
#                                                         y FROM …@sha256 intentaría bajarla; se compara el ID del config)
# mac/viejo.sh --base <tar.gz> lo prueba de verdad en un Docker 20.10 que no puede llegar a nvcr.io.
set -uo pipefail
export LC_ALL=C.UTF-8 2>/dev/null || true
KIT="$(cd "$(dirname "$0")/.." && pwd)"
val() { grep -E "^$1=" "$KIT/caso.env" | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//'; }
BASE="$(val BASE_IMAGEN)"; DIG="$(val BASE_DIGEST)"; PLAT="$(val PLATAFORMA)"
SAL="$HOME/dojo-b5/respaldo"
while [ $# -gt 0 ]; do case "$1" in --salida) SAL="$2"; shift 2;; *) echo "✗ no conozco $1"; exit 2;; esac; done
mkdir -p "$SAL" "$KIT/entrada/anteriores"
TAR="$SAL/l4t-base-r32.7.1-arm64.tar.gz"
ahora() { python3 -c 'import time; print(time.time())'; }
CAP="$KIT/entrada/respaldo.txt"
[ -f "$CAP" ] && mv "$CAP" "$KIT/entrada/anteriores/respaldo-$(date +%Y%m%d-%H%M%S).txt"
{
  echo "# respaldo | respaldar-base.sh v1 | $(date -Iseconds 2>/dev/null) | host $(hostname -s)"
  echo
  echo "### base"
  echo "nombre $BASE"
  echo "digest $DIG"
  T0=$(ahora)
  echo "### pull"
  docker pull --platform "$PLAT" "$BASE@$DIG" 2>&1 | tail -3
  docker tag "$BASE@$DIG" "$BASE" 2>&1
  T1=$(ahora)
  echo "segundos $(python3 -c "print(round($T1 - $T0, 2))")"
  echo "### save"
  docker save --platform "$PLAT" "$BASE" | gzip -1 > "$TAR.tmp" && mv "$TAR.tmp" "$TAR"
  T2=$(ahora)
  echo "archivo $TAR"
  echo "bytes $(wc -c < "$TAR" | tr -d ' ')"
  echo "segundos $(python3 -c "print(round($T2 - $T1, 2))")"
  ( cd "$SAL" && shasum -a 256 "$(basename "$TAR")" > "$(basename "$TAR").sha256" )
  echo "sha256 $(cut -d' ' -f1 "$TAR.sha256")"
  echo "### contenido"
  gunzip -c "$TAR" | tar -xOf - manifest.json | python3 -c 'import json,sys; m=json.load(sys.stdin)[0]; print("config_id sha256:" + m["Config"].split("/")[-1].replace(".json", "")); print("etiquetas " + " ".join(m.get("RepoTags") or [])); print("capas {}".format(len(m["Layers"])))'
  echo "### fin"
} > "$CAP" 2>&1
grep -E "^(bytes|sha256|config_id|capas|segundos)" "$CAP" | tr '\n' ' '; echo
grep -q "^### fin" "$CAP" && [ -s "$TAR" ] && echo "✓ $TAR (y entrada/respaldo.txt)" || { echo "✗ algo falló: mira entrada/respaldo.txt"; exit 1; }
