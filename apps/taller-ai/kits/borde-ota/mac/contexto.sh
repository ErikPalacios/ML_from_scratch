#!/usr/bin/env bash
# Arma el contexto de construcción de la imagen de la estación 7 en ~/dojo-b7/contexto/. En tu Mac.
#   bash mac/contexto.sh                          # encima de la imagen de la estación 6 que dice entrada/estacion6/decision.json
#   bash mac/contexto.sh --base dojo/banda-offline:XXXX
#   bash mac/contexto.sh --salida DIR             # en otra carpeta (para una prueba)
# Copia byte por byte imagen/Dockerfile, .dockerignore e imagen/ota/ (ranuras.py, servicio_ota.py, sombra.py, falso.py), y
# además caso.env y TU pipeline/criterio.py (→ ota/criterio.py: el criterio corre en la Jetson). Escribe BASE_B6 y HUELLA: 12
# hex del sha256 de todo el contexto, base incluida (otro criterio.py o otra base = otra huella).
# La fecha de cada archivo sale de su contenido (como en la estación 6): BuildKit no mete un archivo viejo del mismo tamaño.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
sha256() { if command -v sha256sum > /dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
SAL="${DOJO_B7:-$HOME/dojo-b7}/contexto"; BASE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --salida) SAL="${2:?--salida pide una carpeta}"; shift ;;
    --base) BASE="${2:?--base pide una imagen}"; shift ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
  shift
done
if [ -z "$BASE" ]; then
  D6="$KIT/entrada/estacion6/decision.json"
  [ -f "$D6" ] || { echo "✗ falta $D6 (la decisión de la estación 6): cópiala de ~/dojo-b6/…/decision.json o usa --base"; exit 1; }
  BASE="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["imagen"])' "$D6")"
fi
echo "== la imagen de abajo (estación 6): $BASE"
docker image inspect "$BASE" > /dev/null 2>&1 && echo "   ✓ está en el Docker de tu Mac ($(docker image inspect "$BASE" --format '{{.Architecture}}'))" \
  || echo "   ⚠ no está en el Docker de tu Mac: construir.sh la va a pedir (la estación 6: mac/contexto.sh + mac/construir.sh)"
python3 - "$KIT/pipeline/criterio.py" <<'PY' || { echo "✗ pipeline/criterio.py no es Python 3.6 (corre en la Jetson): arréglalo antes"; exit 1; }
import ast, sys
ast.parse(open(sys.argv[1], encoding="utf-8").read(), feature_version=(3, 6))
PY
rm -rf "$SAL"; mkdir -p "$SAL/ota"
cp "$KIT/imagen/Dockerfile" "$KIT/imagen/.dockerignore" "$SAL/"
for f in ranuras.py servicio_ota.py sombra.py falso.py; do cp "$KIT/imagen/ota/$f" "$SAL/ota/$f"; done
cp "$KIT/pipeline/criterio.py" "$SAL/ota/criterio.py"
cp "$KIT/caso.env" "$SAL/ota/caso.env"
echo "$BASE" > "$SAL/BASE_B6"
HUELLA="$(cd "$SAL" && find . -type f ! -name HUELLA | LC_ALL=C sort | while read -r f; do echo "$(sha256 "$f")  $f"; done | shasum -a 256 | cut -c1-12)"
echo "$HUELLA" > "$SAL/HUELLA"; cp "$SAL/HUELLA" "$SAL/ota/HUELLA"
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
(cd "$SAL" && find . -type f | LC_ALL=C sort | while read -r f; do printf '   %-28s %10s\n' "${f#./}" "$(wc -c < "$f" | tr -d ' ')"; done)
echo "✓ huella $HUELLA → la imagen será $(leer IMAGEN):$HUELLA (DOJO_IMAGEN la cambia)"
