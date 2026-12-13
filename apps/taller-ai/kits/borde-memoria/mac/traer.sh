#!/usr/bin/env bash
# Trae las capturas de la estación 4 de la Jetson a entrada/ (los .txt y los .csv de ~/dojo/memoria/capturas/). Segundos. En tu Mac.
#   bash mac/traer.sh                    # de jetson-dojo:~/dojo/memoria/capturas/
#   bash mac/traer.sh --local /tmp/d     # de una carpeta (la que armó llevar.sh --local)
# La que ya estaba en entrada/ con el mismo nombre se mueve a entrada/anteriores/<nombre>-<fecha>.<ext>: nunca se borra.
# No trae las capturas completas de camara.py (registros/ y *-camara.txt se quedan en la Jetson: son grandes); los
# resúmenes que importan ya van dentro de las de esta estación.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
HOST="$(leer HOST_SSH)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
if [ "${1:-}" = "--local" ]; then
  O="${2:?--local pide una carpeta}/memoria/capturas"
  cp "$O"/*.txt "$O"/*.csv "$TMP/" 2>/dev/null || true
else
  scp -q "$HOST:dojo/memoria/capturas/*.txt" "$HOST:dojo/memoria/capturas/*.csv" "$TMP/" 2>/dev/null || true
fi
rm -f "$TMP"/*-camara.txt
N="$(ls "$TMP" | wc -l | tr -d ' ')"
[ "$N" = 0 ] && { echo "✗ no hay capturas allá todavía (~/dojo/memoria/capturas/)"; exit 1; }
mkdir -p "$KIT/entrada/anteriores"
SELLO="$(date +%Y%m%d-%H%M%S)"
for f in "$TMP"/*; do
  n="$(basename "$f")"
  if [ -f "$KIT/entrada/$n" ]; then mv "$KIT/entrada/$n" "$KIT/entrada/anteriores/${n%.*}-$SELLO.${n##*.}"; fi
  mv "$f" "$KIT/entrada/$n"
  case "$n" in
    *.tegrastats.txt) printf '%-34s %s líneas crudas de tegrastats\n' "$n" "$(grep -c ' RAM ' "$KIT/entrada/$n")" ;;
    *.csv) printf '%-34s %s filas · %s\n' "$n" "$(grep -c '^[0-9]' "$KIT/entrada/$n")" "$(grep -q '^# fin' "$KIT/entrada/$n" && echo 'cerrado' || echo 'SIN «# fin»: se cortó')" ;;
    *) printf '%-34s %s · %s\n' "$n" "$(head -1 "$KIT/entrada/$n" | cut -d'|' -f1,3 | cut -c1-40)" "$(grep -q '^### fin' "$KIT/entrada/$n" && echo completa || echo 'SIN ### fin: se cortó')" ;;
  esac
done
echo "✓ $N archivos en entrada/ (las anteriores, en entrada/anteriores/)"
