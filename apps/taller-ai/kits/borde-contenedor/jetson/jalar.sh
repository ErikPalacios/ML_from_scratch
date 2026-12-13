#!/usr/bin/env bash
# Jala la imagen de TU registro (el de tu Mac: mac/registro.sh) a la Jetson y le pone su nombre de siempre. Minutos la primera vez;
# en una actualización solo bajan las capas que cambiaron («Already exists» = ya la tenía).
#   bash ~/dojo/contenedor/jalar.sh <ip-de-tu-mac>:5005/dojo/banda:<huella>
# Antes, una vez: sudo python3 ~/dojo/contenedor/daemon_json.py --agregar <ip-de-tu-mac>:5005 && sudo pkill -SIGHUP dockerd
# Deja capturas/jalar.txt (o jalar-<n>.txt si ya había una).
set -uo pipefail
export LC_ALL=C.UTF-8 2>/dev/null || true
AQUI="$(cd "$(dirname "$0")" && pwd)"
val() { grep -E "^$1=" "$AQUI/caso.env" | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//'; }
REF="${1:?uso: bash jalar.sh <ip-de-tu-mac>:5005/dojo/banda:<huella>}"
ETIQ="${REF##*:}"; LOCAL="${DOJO_IMAGEN:-$(val IMAGEN)}:$ETIQ"
mkdir -p "$AQUI/capturas"
SAL="$AQUI/capturas/jalar.txt"; n=2
while [ -f "$SAL" ]; do SAL="$AQUI/capturas/jalar-$n.txt"; n=$((n + 1)); done
ahora() { python3 -c 'import time; print(time.time())'; }
{
  echo "# jalar | jalar.sh v1 | $(date -Iseconds 2>/dev/null) | host $(hostname)"
  echo
  echo "### docker"
  docker version --format 'docker {{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}'
  docker info 2>/dev/null | grep -A3 "Insecure Registries" | sed 's/^ *//'
  echo "### pull"
  echo "docker pull $REF"
  T0=$(ahora)
  docker pull "$REF" 2>&1 | grep -vE "Waiting|Downloading|Extracting|Verifying|Pulling fs layer"; RC=${PIPESTATUS[0]}
  T1=$(ahora)
  echo "codigo $RC"
  echo "segundos $(python3 -c "print(round($T1 - $T0, 2))")"
  echo "### imagen"
  docker tag "$REF" "$LOCAL" 2>&1 && echo "etiqueta $LOCAL"
  docker image inspect -f 'id {{.Id}}{{"\n"}}arquitectura {{.Os}}/{{.Architecture}}{{"\n"}}bytes {{.Size}}' "$LOCAL" 2>&1
  echo "### fin"
} > "$SAL" 2>&1
grep -E "^(codigo|segundos|id) " "$SAL" | tr '\n' ' '; echo
echo "→ $SAL"
grep -q "^codigo 0" "$SAL"
