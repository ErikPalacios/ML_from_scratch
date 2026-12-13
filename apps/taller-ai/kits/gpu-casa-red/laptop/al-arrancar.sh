#!/usr/bin/env bash
# Lo que corre en la laptop cada vez que Windows inicia sesión: estación 8 de «Tu GPU en casa». Dado: no se toca.
# Lo lanza la tarea programada de windows/arranque.ps1 («al iniciar sesión»), así:
#   C:\Program Files\WSL\wsl.exe -d Ubuntu-24.04 --cd ~ --exec bash dojo/casa/laptop/al-arrancar.sh tarea
# A mano (para probarlo, o si la tarea no corrió): bash ~/dojo/casa/laptop/al-arrancar.sh a-mano
#
# Hace tres cosas:
# 1) Anota la hora de cada paso del arranque en ~/dojo/casa/arranques/<fecha>.txt (y la copia en arranques/ultimo.txt):
#    cuándo arrancó Windows (LastBootUpTime, que se lee con powershell.exe desde WSL), cuándo corrió esto (y quién lo corrió:
#    la tarea o una persona), cuándo contestó Docker, cuándo el motor y cuándo el gateway. Cada hora con su zona: tu Mac
#    las compara con las suyas (mac/apagon.sh mide la diferencia entre los dos relojes).
# 2) Se asegura de que la casa esté arriba: los contenedores vuelven solos cuando Docker arranca (restart: unless-stopped);
#    aun así corre «docker compose up -d», que no toca lo que ya está corriendo y levanta lo que falte.
# 3) Se queda vivo (sleep infinity): mientras este proceso viva, WSL no apaga Ubuntu por estar «ocioso» (los servicios de
#    systemd, Docker incluido, NO lo mantienen vivo; .wslconfig con instanceIdleTimeout=-1 es la otra mitad).
set -uo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
QUIEN="${1:-a-mano}"
cd "$KIT" || exit 1
leer() { grep -m1 "^$1=" caso.env | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
COMPOSE=(docker compose --env-file casa/casa.env -f casa/compose.yaml)
ESPERA_S=900                                     # 15 min por paso: más que eso ya es una falla, y queda anotada
mkdir -p arranques
SALIDA="arranques/$(date +%Y%m%d-%H%M%S).txt"
ahora() { date -Iseconds; }
evento() { echo "$(ahora) $*" >> "$SALIDA"; cp "$SALIDA" arranques/ultimo.txt; }
esperar() {   # esperar <evento> <comando…>: anota el evento cuando el comando sale bien; «falla <evento>» si no
  local nombre="$1" t0; shift; t0=$(date +%s)
  while [ $(( $(date +%s) - t0 )) -lt "$ESPERA_S" ]; do
    if "$@" >/dev/null 2>&1; then evento "$nombre"; return 0; fi
    sleep 2
  done
  evento falla "$nombre (no contestó en $ESPERA_S s)"; return 1
}

{ echo "# arranque | al-arrancar.sh v1 | $(ahora) | $(hostname)"
  echo
  echo "### eventos"; } > "$SALIDA"
# LastBootUpTime: cuándo prendió Windows (no cuándo inició sesión). powershell.exe corre en Windows desde WSL (interop).
ARRANCO="$(cd /mnt/c && powershell.exe -NoProfile -Command \
  "(Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('yyyy-MM-ddTHH:mm:sszzz')" 2>/dev/null | tr -d '\r')"
# El evento 6008 del registro System: «el apagado anterior fue inesperado» (un corte de luz deja uno al volver a prender).
CORTE="$(cd /mnt/c && powershell.exe -NoProfile -Command \
  "\$e = Get-WinEvent -FilterHashtable @{LogName='System'; Id=6008; StartTime=(Get-CimInstance Win32_OperatingSystem).LastBootUpTime} -MaxEvents 1 -ErrorAction SilentlyContinue; if (\$e) { 'si' } else { 'no' }" 2>/dev/null | tr -d '\r')"
if [ -n "$ARRANCO" ]; then
  echo "$ARRANCO windows-arranco apagado-inesperado=${CORTE:-?}" >> "$SALIDA"
else
  evento falla "windows-arranco (powershell.exe no contestó: ¿interop de WSL apagado?)"
fi
evento tarea "quien=$QUIEN"
esperar docker docker info
if [ -f casa/casa.env ]; then
  "${COMPOSE[@]}" up -d >> arranques/compose.log 2>&1 || evento falla "compose up (arranques/compose.log)"
  esperar motor-listo curl -sf --max-time 3 "http://127.0.0.1:$(leer MOTOR_PUERTO)/v1/models"
  esperar gateway-listo curl -sf --max-time 3 "http://127.0.0.1:$(leer GATEWAY_PUERTO)/health/liveliness"
else
  evento falla "casa/casa.env no existe: la casa nunca se instaló (laptop/casa.sh subir)"
fi
echo "### fin" >> "$SALIDA"
cp "$SALIDA" arranques/ultimo.txt
# Que WSL no apague Ubuntu: este proceso se queda. La tarea de Windows lo mantiene abierto, sin ventana.
exec sleep infinity
