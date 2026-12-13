#!/usr/bin/env bash
# Arma el contexto de construcción de la imagen de la estación 6 en ~/dojo-b6/contexto/. En tu Mac.
#   bash mac/contexto.sh                       # encima de la imagen de la estación 5 que dice entrada/estacion5/decision.json
#   bash mac/contexto.sh --base dojo/banda:XXXX   # encima de otra
#   bash mac/contexto.sh --salida DIR          # en otra carpeta (para una prueba)
# Copia byte por byte imagen/Dockerfile, .dockerignore e imagen/offline/ (el código y la captura sintética, revisada contra su
# sha256 de caso.env), con caso.env dentro de offline/. Escribe BASE_B5 (la imagen de abajo) y HUELLA: 12 hex del sha256 de
# todo el contexto, base incluida (otra base = otra huella).
# La fecha de cada archivo sale de su contenido (2026-01-01 + unos segundos que dependen de su sha256): la capa no cambia por la
# hora, y si el contenido cambia, cambia la fecha. Con UNA fecha fija para todo, BuildKit (que manda el contexto comparando
# fecha y tamaño) puede creer que un archivo del mismo tamaño no cambió y meter el viejo: se vio en la Mac con HUELLA.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
sha256() { if command -v sha256sum > /dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
SAL="${DOJO_B6:-$HOME/dojo-b6}/contexto"; BASE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --salida) SAL="${2:?--salida pide una carpeta}"; shift ;;
    --base) BASE="${2:?--base pide una imagen}"; shift ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
  shift
done
if [ -z "$BASE" ]; then
  D5="$KIT/entrada/estacion5/decision.json"
  [ -f "$D5" ] || { echo "✗ falta $D5 (la decisión de la estación 5): cópiala de ~/dojo-b5/…/decision.json o usa --base"; exit 1; }
  BASE="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["imagen"])' "$D5")"
fi
echo "== la imagen de abajo (estación 5): $BASE"
docker image inspect "$BASE" > /dev/null 2>&1 && echo "   ✓ está en el Docker de tu Mac ($(docker image inspect "$BASE" --format '{{.Architecture}}'))" \
  || echo "   ⚠ no está en el Docker de tu Mac: construir.sh la va a pedir (bash ~/…/borde-contenedor/mac/construir.sh)"
S="$(sha256 "$KIT/imagen/offline/sintetica/correr-video-vic.txt")"
[ "$S" = "$(leer SINTETICA_SHA256)" ] || { echo "✗ imagen/offline/sintetica/correr-video-vic.txt no es la copia de la estación 3 (SINTETICA_SHA256)"; exit 1; }
echo "   ✓ la captura sintética es la de la estación 3 (${S:0:16}…)"
rm -rf "$SAL"; mkdir -p "$SAL/offline/sintetica"
cp "$KIT/imagen/Dockerfile" "$KIT/imagen/.dockerignore" "$SAL/"
cp "$KIT/caso.env" "$SAL/offline/caso.env"
for f in evento.py buffer.py banda.py enviador.py servicio.py; do cp "$KIT/imagen/offline/$f" "$SAL/offline/$f"; done
cp "$KIT/imagen/offline/sintetica/correr-video-vic.txt" "$SAL/offline/sintetica/"
echo "$BASE" > "$SAL/BASE_B5"
HUELLA="$(cd "$SAL" && find . -type f ! -name HUELLA | LC_ALL=C sort | while read -r f; do echo "$(sha256 "$f")  $f"; done | shasum -a 256 | cut -c1-12)"
echo "$HUELLA" > "$SAL/HUELLA"; cp "$SAL/HUELLA" "$SAL/offline/HUELLA"
python3 - "$SAL" <<'PY'
import hashlib, os, sys
base = 1767225600                                    # 2026-01-01 00:00 UTC
for raiz, dirs, archivos in os.walk(sys.argv[1]):
    for a in archivos:
        p = os.path.join(raiz, a)
        t = base + int(hashlib.sha256(open(p, "rb").read()).hexdigest()[:8], 16) % 31536000
        os.utime(p, (t, t))
    os.utime(raiz, (base, base))
PY
echo "== el contexto: $SAL ($(du -sh "$SAL" | cut -f1), $(find "$SAL" -type f | wc -l | tr -d ' ') archivos)"
(cd "$SAL" && find . -type f | LC_ALL=C sort | while read -r f; do printf '   %-36s %10s\n' "${f#./}" "$(wc -c < "$f" | tr -d ' ')"; done)
echo "✓ huella $HUELLA → la imagen será $(leer IMAGEN):$HUELLA (DOJO_IMAGEN la cambia)"
