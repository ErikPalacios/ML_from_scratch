#!/usr/bin/env bash
# Solo revisa (no instala ni cambia nada) lo que la estación 8 necesita de la Jetson. ≈ 10 s. Deja capturas/preparar.txt.
#   bash ~/dojo/vigila/preparar.sh
# Las estaciones 6 y 7 (el token, receptor.url, ~/dojo/ota/servicio.sh), la imagen, el reloj (¿NTP sincronizado? ¿hay pila de
# reloj?), el modo de energía (nvpmodel: solo de testigo; el vigía lo deduce de /sys), las zonas térmicas que hay, la memoria
# y lo libre en la microSD. Lo que el vigía va a leer, leído aquí una vez por fuera del contenedor.
set -uo pipefail
source "$(dirname "$0")/comun.sh"
OFF="${DOJO_OFFLINE_DIR:-$AQUI/../offline}"
SAL="$(salida preparar)"
{
  cabecera preparar preparar.sh
  echo "### estaciones"
  for f in "$OFF/secretos/token" "$OFF/receptor.url" "$OTA_DIR/servicio.sh" "$OTA_DIR/imagen.txt"; do
    if [ -f "$f" ]; then echo "ok $f"; else echo "falta $f"; fi
  done
  echo "receptor $(cat "$OFF/receptor.url" 2>/dev/null || echo '-')"
  echo "imagen_b7 $(cat "$OTA_DIR/imagen.txt" 2>/dev/null || echo '-')"
  echo "### imagen"
  echo "imagen ${IMG:-(falta imagen.txt: jalar.sh la deja)}"
  [ -n "$IMG" ] && docker image inspect -f 'id {{.Id}}{{"\n"}}arquitectura {{.Os}}/{{.Architecture}}{{"\n"}}bytes {{.Size}}' "$IMG" 2>&1
  [ -n "$IMG" ] && docker run --rm --entrypoint python3 "$IMG" -c 'import sys; sys.path[:0] = ["/opt/dojo/vigila", "/opt/dojo/offline", "/opt/dojo/ota"]; import vigia, metricas, medidas; print(vigia.VERSION, "·", metricas.VERSION, "·", medidas.VERSION)' 2>&1 | tail -1
  echo "### banda"
  docker inspect -f 'contenedor {{.Name}} {{.State.Status}} salud={{if .State.Health}}{{.State.Health.Status}}{{else}}-{{end}} imagen={{.Config.Image}}' "$CB" 2>&1
  echo "### reloj"
  date -u +"utc %Y-%m-%dT%H:%M:%SZ"
  timedatectl 2>&1 | grep -iE "synchronized|NTP service|RTC time|Time zone" | sed 's/^ *//'
  echo "rtc0 $(cat /sys/class/rtc/rtc0/name 2>/dev/null || echo '-') · rtc1 $(cat /sys/class/rtc/rtc1/name 2>/dev/null || echo '-')"
  echo "boot_id $(cat /proc/sys/kernel/random/boot_id)"
  echo "uptime_s $(cut -d' ' -f1 /proc/uptime)"
  echo "### energia"
  echo "nvpmodel $(nvpmodel -q 2>/dev/null | tr '\n' ' ' || echo '-')"
  echo "cpu_en_linea $(cat /sys/devices/system/cpu/online 2>/dev/null)"
  echo "cpu_tope_khz $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq 2>/dev/null || echo '-')"
  for d in /sys/devices/gpu.0/devfreq/*/ /sys/devices/57000000.gpu/devfreq/*/; do
    [ -f "$d/max_freq" ] && echo "gpu_devfreq $d cur $(cat "$d/cur_freq") max $(cat "$d/max_freq")"
  done
  echo "gpu_load $(cat /sys/devices/gpu.0/load 2>/dev/null || echo '-')"
  echo "### zonas"
  for z in /sys/class/thermal/thermal_zone*; do echo "$(basename "$z") $(cat "$z/type") $(cat "$z/temp")"; done
  echo "### memoria"
  grep -E "^(MemTotal|MemAvailable|SwapTotal|SwapFree|NvMapMemUsed):" /proc/meminfo
  echo "### disco"
  df -h / | tail -1
  echo "libre_mb $(python3 -c 'import os; s=os.statvfs("/"); print(s.f_bavail * s.f_frsize // 1048576)')"
  echo "### fin"
} > "$SAL" 2>&1
cat "$SAL"
echo "→ $SAL"
