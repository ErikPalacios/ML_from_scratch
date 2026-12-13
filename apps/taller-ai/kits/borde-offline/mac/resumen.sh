#!/usr/bin/env bash
# Guarda el resumen del receptor (GET /resumen con el token) en entrada/<nombre>.json. En tu Mac, con el receptor corriendo.
#   bash mac/resumen.sh                    # → entrada/resumen.json
#   bash mac/resumen.sh resumen-sin-red    # → entrada/resumen-sin-red.json (después de jetson/sin-red.sh)
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
B6="${DOJO_B6:-$HOME/dojo-b6}"; NOMBRE="${1:-resumen}"
URL="${DOJO_RECEPTOR:-$(cat "$B6/receptor.url" 2>/dev/null)}"
[ -n "$URL" ] || { echo "✗ no sé dónde está el receptor: bash mac/receptor.sh arrancar"; exit 1; }
mkdir -p "$KIT/entrada"
curl -sf -m 10 -H "Authorization: Bearer $(cat "$B6/secretos/token")" "$URL/resumen" | python3 -m json.tool > "$KIT/entrada/$NOMBRE.json"
echo "✓ entrada/$NOMBRE.json ($(python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["eventos"], "eventos,", r["duplicados_ignorados"], "duplicados ignorados")' "$KIT/entrada/$NOMBRE.json"))"
