#!/usr/bin/env bash
# Lleva a la Jetson lo de la estación 7. En tu Mac.
#   bash mac/llevar.sh                               # los scripts: jetson/*.sh y caso.env a ~/dojo/ota/ (+ imagen.txt). Segundos
#   bash mac/llevar.sh --paquete ~/dojo-b7/paquete/m2-…   # un paquete a ~/dojo/ota/entrante/<version>/ (≈ 99 MB)
#   bash mac/llevar.sh --local /tmp/d [--paquete …]       # sin Jetson: arma ~/dojo/ota en una carpeta de tu Mac (las pruebas)
# El paquete viaja por SSH (tar por el túnel cifrado) a una carpeta temporal y se renombra al final: si se corta, no queda
# un paquete a medias con su nombre. Después, allá, «ota.sh instalar» revisa cada sha256 contra el manifiesto (otra vez).
# Deja entrada/llevar-<version>.txt con los bytes, los segundos y los MB/s del viaje (lo que cuesta cada modelo nuevo por red).
# La imagen no viaja aquí (mac/subir.sh + jetson/jalar.sh) ni lo de la estación 6 (ya está en ~/dojo/offline).
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
B7="${DOJO_B7:-$HOME/dojo-b7}"; LOCAL=""; PAQ=""
while [ $# -gt 0 ]; do
  case "$1" in
    --local) LOCAL="${2:?--local pide una carpeta}"; shift 2 ;;
    --paquete) PAQ="${2:?--paquete pide la carpeta del paquete}"; shift 2 ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
done
HOST="${DOJO_HOST:-$(leer HOST_SSH)}"
ahora() { python3 -c 'import time; print("%.2f" % time.time())'; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
if [ -z "$PAQ" ]; then
  C="$TMP/ota"; mkdir -p "$C/capturas" "$C/entrante"
  cp "$KIT"/jetson/*.sh "$KIT/caso.env" "$C/"
  [ -f "$B7/imagen.txt" ] && cp "$B7/imagen.txt" "$C/imagen.txt"
  echo "== lo que viaja: $(find "$C" -type f | wc -l | tr -d ' ') archivos · imagen $(cat "$C/imagen.txt" 2>/dev/null || echo '(todavía no: jalar.sh la deja)')"
  if [ -n "$LOCAL" ]; then
    mkdir -p "$LOCAL"; COPYFILE_DISABLE=1 tar -C "$TMP" -cf - ota | tar -C "$LOCAL" -xf -; echo "✓ en $LOCAL/ota (sin Jetson)"
  else
    COPYFILE_DISABLE=1 tar -C "$TMP" -czf - ota | ssh "$HOST" 'mkdir -p ~/dojo && tar -xzf - -C ~/dojo && ls ~/dojo/ota'
    echo "✓ en $HOST:~/dojo/ota/"
  fi
  exit 0
fi
PAQ="${PAQ%/}"
[ -f "$PAQ/manifiesto.json" ] || { echo "✗ $PAQ no tiene manifiesto.json: pipeline/paquete.py lo arma"; exit 1; }
V="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$PAQ/manifiesto.json")"
BYTES="$(find "$PAQ" -type f -exec stat -f %z {} + | awk '{s+=$1} END {print s}')"
SAL="$KIT/entrada/llevar-$V.txt"; mkdir -p "$KIT/entrada"
{
  echo "# llevar | llevar.sh v1 | $(date +%Y-%m-%dT%H:%M:%S%z) | host $(hostname -s)"
  echo
  echo "### paquete"
  echo "version $V"
  echo "bytes $BYTES"
  echo "archivos $(find "$PAQ" -type f | wc -l | tr -d ' ')"
  echo "### viaje"
  echo "destino ${LOCAL:-$HOST}:~/dojo/ota/entrante/$V/"
  T0="$(ahora)"
  if [ -n "$LOCAL" ]; then
    mkdir -p "$LOCAL/ota/entrante"; rm -rf "$LOCAL/ota/entrante/.$V.llegando"
    COPYFILE_DISABLE=1 tar -C "$PAQ" -cf - . | (mkdir -p "$LOCAL/ota/entrante/.$V.llegando" && tar -C "$LOCAL/ota/entrante/.$V.llegando" -xf -)
    rm -rf "$LOCAL/ota/entrante/$V"; mv "$LOCAL/ota/entrante/.$V.llegando" "$LOCAL/ota/entrante/$V"; RC=$?
  else
    # sin -z: el ONNX casi no se comprime y en la Jetson descomprimir cuesta CPU
    COPYFILE_DISABLE=1 tar -C "$PAQ" -cf - . | ssh "$HOST" "set -e; d=~/dojo/ota/entrante; rm -rf \$d/.$V.llegando; mkdir -p \$d/.$V.llegando; tar -xf - -C \$d/.$V.llegando; rm -rf \$d/$V; mv \$d/.$V.llegando \$d/$V; sync"
    RC=$?
  fi
  T1="$(ahora)"
  echo "codigo $RC"
  echo "segundos $(python3 -c "print('%.2f' % ($T1 - $T0))")"
  echo "mb_s $(python3 -c "print('%.1f' % ($BYTES / 1e6 / max(0.01, $T1 - $T0)))")"
  echo "### fin"
} > "$SAL" 2>&1
grep -E "^(version|bytes|codigo|segundos|mb_s) " "$SAL" | tr '\n' ' '; echo
echo "→ $SAL · allá: bash ~/dojo/ota/ota.sh instalar $V"
grep -q "^codigo 0" "$SAL"
