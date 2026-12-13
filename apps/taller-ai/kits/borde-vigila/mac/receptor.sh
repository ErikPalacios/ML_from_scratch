#!/usr/bin/env bash
# Arranca, para o revisa el receptor de la estación 8 (mac/receptor_vigila.py: el de la estación 6 + POST /metricas) en tu Mac,
# en segundo plano. Mismo puerto, misma base (~/dojo-b6/recibido/recibido.db), mismo token y misma URL que el de la estación 6:
# la Jetson no nota el cambio. Si corre el de la estación 6, arrancar te pide pararlo antes (los dos no caben en un puerto).
#   bash mac/receptor.sh arrancar                 # en la IP de tu Mac en tu red (ipconfig getifaddr en0), puerto 8765
#   bash mac/receptor.sh arrancar --ip 192.168.1.7 --red 192.168.1.0/24
#   bash mac/receptor.sh estado                   # ¿vivo? (GET /salud) y el resumen (GET /resumen con el token)
#   bash mac/receptor.sh parar
# Guarda en ~/dojo-b6/recibido/ (recibido.db, fotos/, receptor.log, receptor.pid) y deja la URL en ~/dojo-b6/receptor.url
# (mac/llevar.sh la lleva a la Jetson). El firewall de macOS viene apagado; si lo tienes prendido, la primera vez pregunta si
# «python3» acepta conexiones entrantes: dile que sí (estado muestra cómo está).
set -uo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
B6="${DOJO_B6:-$HOME/dojo-b6}"; DATOS="$B6/recibido"; PID="$DATOS/receptor.pid"; LOG="$DATOS/receptor.log"
PUERTO="$(leer PUERTO_RECEPTOR)"; IP=""; RED=()
ACCION="${1:-estado}"; shift || true
while [ $# -gt 0 ]; do
  case "$1" in
    --ip) IP="${2:?--ip pide la IP de tu Mac}"; shift ;;
    --red) RED+=(--red "${2:?--red pide una red CIDR}"); shift ;;
    --puerto) PUERTO="${2:?}"; shift ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
  shift
done
vivo() { [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2> /dev/null; }
case "$ACCION" in
  arrancar)
    if vivo; then
      if ps -o args= -p "$(cat "$PID")" | grep -q receptor_vigila; then echo "✓ ya corre (pid $(cat "$PID")): $(cat "$B6/receptor.url" 2>/dev/null)"; exit 0; fi
      echo "✗ corre el receptor de la estación 6 (pid $(cat "$PID")): bash mac/receptor.sh parar y luego arrancar"; exit 1
    fi
    [ -f "$B6/secretos/token" ] || { echo "✗ no hay token: bash mac/token.sh"; exit 1; }
    [ -n "$IP" ] || IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null)"
    [ -n "$IP" ] || { echo "✗ no encontré la IP de tu Mac: --ip <la de tu Mac en tu red>"; exit 1; }
    mkdir -p "$DATOS"
    nohup python3 "$KIT/mac/receptor_vigila.py" --escuchar "$IP:$PUERTO" --token-archivo "$B6/secretos/token" --datos "$DATOS" ${RED[@]+"${RED[@]}"} >> "$LOG" 2>&1 &
    echo $! > "$PID"
    sleep 1
    vivo || { echo "✗ no arrancó:"; tail -5 "$LOG"; exit 1; }
    echo "http://$IP:$PUERTO" > "$B6/receptor.url"
    echo "✓ receptor en http://$IP:$PUERTO (pid $(cat "$PID")) · datos $DATOS · log $LOG"
    curl -s -m 3 "http://$IP:$PUERTO/salud" ;;
  parar)
    vivo && kill "$(cat "$PID")" && echo "✓ paré el receptor (pid $(cat "$PID"))" || echo "no corría"
    rm -f "$PID" ;;
  estado)
    vivo || { echo "✗ el receptor no corre (bash mac/receptor.sh arrancar)"; exit 1; }
    URL="$(cat "$B6/receptor.url")"
    echo "✓ corre (pid $(cat "$PID")) en $URL · salud: $(curl -s -m 3 "$URL/salud")"
    echo "  firewall de macOS: $(/usr/libexec/ApplicationFirewall/socketfilterfw --getglobalstate 2>/dev/null | sed 's/^Firewall is //' || echo '?')"
    curl -s -m 5 -H "Authorization: Bearer $(cat "$B6/secretos/token")" "$URL/resumen" | python3 -c '
import json, sys
r = json.load(sys.stdin)
print("eventos {eventos} · aceptados {aceptados} · duplicados ignorados {duplicados_ignorados} · rechazados {rechazados} · fotos {fotos_recibidas}/{fotos_anunciadas}".format(**r))
for a in r["arranques"]:
    print("  {banda} {} recibidos {recibidos} seq {seq_min}..{seq_max} huecos {n_huecos}".format(a["arranque"][:8], **a))'
    echo "  métricas: $(curl -s -m 5 -H "Authorization: Bearer $(cat "$B6/secretos/token")" "$URL/metricas/resumen" | head -c 600)" ;;
  *) echo "uso: bash mac/receptor.sh arrancar|parar|estado"; exit 2 ;;
esac
