#!/usr/bin/env bash
# Conecta Claude Code a tu servidor MCP (el de mundo/fondo.py) en la carpeta que dejó probar-fallas.sh (con la
# solución puesta), graba lo que sale y lo quita al final. Toca la configuración de Claude Code solo con --scope local
# (la de esta carpeta, en ~/.claude.json) y la deja como estaba. Con PREGUNTA=1, además una sola llamada corta a
# `claude -p` (gasta uso de la cuenta de quien tenga la sesión de Claude Code abierta).
# Deja cada salida real en <carpeta>-claude.log.
# Uso: bash probar.sh /ruta/x && bash probar-fallas.sh /ruta/x && bash probar-claude.sh /ruta/x
set -uo pipefail
D="$1"; LOG="$D-claude.log"; : > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
paso "cc version" sh -c 'claude --version'
paso "cc arrancar" python3 mundo/fondo.py arrancar
pasoh "cc add" <<'EOF'
claude mcp add --transport http --scope local tienda http://127.0.0.1:9943/mcp \
  --header "Authorization: Bearer $(python3 mundo/tokens.py panel cli-09)" | sed -E 's/(Bearer )dojo\.[^"]*/\1…/'
EOF
paso "cc list" sh -c 'claude mcp list | grep "^tienda"'
if [ "${PREGUNTA:-0}" = 1 ]; then
  pasoh "cc pregunta" <<'EOF'
claude -p --allowedTools "mcp__tienda__get_order" "Usa la tool get_order del servidor tienda con el pedido A-1041 y dime su estado y su total, en una línea."
EOF
fi
paso "cc remove" claude mcp remove --scope local tienda
paso "cc quedo" sh -c 'echo "servidores llamados tienda: $(claude mcp list | grep -c "^tienda")"'
paso "cc parar" python3 mundo/fondo.py parar
