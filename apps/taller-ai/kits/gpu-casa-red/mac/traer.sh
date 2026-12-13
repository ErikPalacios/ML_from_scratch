#!/usr/bin/env bash
# shellcheck disable=SC2029  # $REMOTO y lo demás se expanden en tu Mac a propósito (nombres fijos, sin espacios)
# Lo que va y viene entre tu Mac y la laptop en la estación 8 de «Tu GPU en casa». Dado: no se toca. Corre en tu Mac:
#   bash mac/traer.sh kit       # el kit a la laptop (~/dojo/casa) con casa/casa.env de tu plan, y los .ps1 a C:\dojo-casa
#   bash mac/traer.sh red       # C:\dojo-casa\red.txt (de windows/red.ps1)  → entrada/red-windows.txt
#   bash mac/traer.sh estado    # corre laptop/casa.sh estado y trae          → entrada/red-wsl.txt
#   bash mac/traer.sh llaves    # SOLO aula.llave, prometheus.llave y metricas.token → secretos/ (la maestra NUNCA)
#   bash mac/traer.sh sonda     # tu Mac toca cada puerta de la laptop        → entrada/sonda.json
#   bash mac/traer.sh vigilar   # escribe los objetivos con la IP de la laptop y levanta el Prometheus de tu Mac
# La IP de la laptop sale de tu ~/.ssh/config (el HostName del alias laptop-dojo, estación 2); LAPTOP_IP=… la cambia. Lo
# viejo de entrada/ se mueve a entrada/anteriores/, nunca se borra. Pide la estación 2 (ssh laptop-dojo).
set -euo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
ACCION="${1:-}"
HOST="${LAPTOP:-laptop-dojo}"
REMOTO="dojo/casa"
cd "$KIT"
leer() { grep -m1 "^$1=" caso.env | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
ip_laptop() {
  if [ -n "${LAPTOP_IP:-}" ]; then echo "$LAPTOP_IP"; return; fi
  local h; h="$(ssh -G "$HOST" | awk '/^hostname /{print $2}')"
  case "$h" in
    *[!0-9.]*) python3 -c "import socket,sys; print(socket.gethostbyname(sys.argv[1]))" "$h" ;;   # un nombre: se resuelve
    *) echo "$h" ;;
  esac
}
guardar_viejo() {   # guardar_viejo <archivo de entrada/>: si existe, se mueve a entrada/anteriores/ con la fecha
  if [ -e "$1" ]; then
    mkdir -p entrada/anteriores
    mv "$1" "entrada/anteriores/$(basename "$1").$(date +%Y%m%d-%H%M%S)"
  fi
}

case "$ACCION" in
  kit)
    [ -f casa/casa.env ] || { echo "✗ falta casa/casa.env: python3 pipeline/plan.py"; exit 1; }
    ssh "$HOST" "mkdir -p ~/$REMOTO/modelos /mnt/c/dojo-casa"
    tar -czf - caso.env casa/compose.yaml casa/gateway.yaml casa/casa.env laptop windows | ssh "$HOST" "tar -xzf - -C ~/$REMOTO"
    ssh "$HOST" "cp ~/$REMOTO/windows/*.ps1 /mnt/c/dojo-casa/ && chmod +x ~/$REMOTO/laptop/*.sh"
    GGUF="$(leer GGUF_Q4)"
    ssh "$HOST" "test -f ~/$REMOTO/modelos/$GGUF || cp ~/dojo/calor/modelos/$GGUF ~/$REMOTO/modelos/ 2>/dev/null || cp ~/dojo/servir/modelos/$GGUF ~/$REMOTO/modelos/ 2>/dev/null || echo 'ojo: sin el GGUF (bash ~/$REMOTO/laptop/bajar.sh q4)'"
    echo "✓ el kit en la laptop: ~/$REMOTO (casa.env de tu plan) y los .ps1 en C:\\dojo-casa"
    ;;
  red)
    guardar_viejo entrada/red-windows.txt
    scp -q "$HOST:/mnt/c/dojo-casa/red.txt" entrada/red-windows.txt
    head -n 1 entrada/red-windows.txt; echo "→ entrada/red-windows.txt"
    ;;
  estado)
    ssh "$HOST" "bash ~/$REMOTO/laptop/casa.sh estado" >/dev/null
    guardar_viejo entrada/red-wsl.txt
    scp -q "$HOST:$REMOTO/estado/red-wsl.txt" entrada/red-wsl.txt
    sed -n '/### escuchas/,/### fin/p' entrada/red-wsl.txt; echo "→ entrada/red-wsl.txt"
    ;;
  llaves)
    mkdir -p secretos && chmod 700 secretos
    for f in aula.llave prometheus.llave metricas.token; do      # estas tres y ninguna más: la maestra se queda en la laptop
      scp -q "$HOST:$REMOTO/secretos/$f" "secretos/$f"
      chmod 600 "secretos/$f"
    done
    echo "✓ secretos/: aula.llave, prometheus.llave, metricas.token (600). La maestra no salió de la laptop."
    ;;
  sonda)
    guardar_viejo entrada/sonda.json
    python3 mundo/sonda.py --ip "$(ip_laptop)"
    ;;
  vigilar)
    IP="$(ip_laptop)"
    echo "[{\"targets\": [\"$IP:$(leer GATEWAY_PUERTO)\"], \"labels\": {\"maquina\": \"laptop\"}}]" > mac/prometheus/objetivos/gateway.json
    echo "[{\"targets\": [\"$IP:$(leer METRICAS_PUERTO)\"], \"labels\": {\"maquina\": \"laptop\"}}]" > mac/prometheus/objetivos/laptop.json
    for f in prometheus.llave metricas.token; do [ -f "secretos/$f" ] || { echo "✗ falta secretos/$f: bash mac/traer.sh llaves"; exit 1; }; done
    docker compose -f mac/prometheus/compose.yaml up -d
    echo "✓ Prometheus en http://127.0.0.1:$(leer PROMETHEUS_PUERTO) leyendo $IP (en 30 s: …/targets debe decir UP en los dos)"
    ;;
  *)
    echo "uso: bash $0 kit | red | estado | llaves | sonda | vigilar"; exit 2 ;;
esac
