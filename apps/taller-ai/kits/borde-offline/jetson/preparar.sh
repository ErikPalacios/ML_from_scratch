#!/usr/bin/env bash
# Solo revisa (no instala ni cambia nada) lo que la estación 6 necesita de la Jetson. ≈ 5 s. Deja capturas/preparar.txt.
#   bash ~/dojo/offline/preparar.sh
# Docker y que arranque solo (systemd), los volúmenes y la imagen, el token (y sus permisos), la URL del receptor y si se llega,
# la microSD (/ en ext4, sus opciones y lo libre), el SQLite de la imagen y el reloj (sin NTP, la hora de la Jetson puede ir mal).
set -uo pipefail
source "$(dirname "$0")/comun.sh"
SAL="$(salida preparar)"
{
  cabecera preparar preparar.sh
  echo "### docker"
  docker version --format 'docker {{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}' 2>&1
  if command -v systemctl > /dev/null; then
    for u in docker containerd; do echo "systemd $u $(systemctl is-enabled $u 2>&1) $(systemctl is-active $u 2>&1)"; done
  else echo "systemd no hay (no es la Jetson)"; fi
  echo "### imagen"
  echo "imagen ${IMG:-(falta imagen.txt: jalar.sh la deja)}"
  [ -n "$IMG" ] && docker image inspect -f 'id {{.Id}}{{"\n"}}arquitectura {{.Os}}/{{.Architecture}}{{"\n"}}bytes {{.Size}}' "$IMG" 2>&1
  [ -n "$IMG" ] && docker run --rm --entrypoint python3 "$IMG" /opt/dojo/offline/servicio.py info 2>&1 | head -5
  echo "decision_b5 $(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["imagen"], "muestra" if d.get("muestra") else "real")' "$AQUI/decision-b5.json" 2>&1)"
  echo "### volumenes"
  for v in "$(val VOLUMEN_MOTORES)" "$VOL_DATOS"; do echo "volumen $v $(docker volume inspect -f '{{.Mountpoint}}' "$v" 2>/dev/null || echo 'no existe (servicio.sh lo crea)')"; done
  echo "### token"
  if [ -f "$TOKEN" ]; then echo "token $TOKEN permisos $(permisos "$TOKEN") bytes $(wc -c < "$TOKEN" | tr -d ' ')"; else echo "token falta (en la Mac: bash mac/token.sh --llevar)"; fi
  echo "### receptor"
  echo "url ${URL:-falta}"
  [ -n "$URL" ] && echo "salud $(python3 -c 'import sys,urllib.request; print(urllib.request.urlopen(sys.argv[1] + "/salud", timeout=5).read().decode().strip())' "$URL" 2>&1 | tail -1)"
  echo "### disco"
  df -h / | tail -1
  command -v findmnt > /dev/null && echo "montaje $(findmnt -no SOURCE,FSTYPE,OPTIONS /)" || grep -E " / " /proc/mounts 2>/dev/null | head -1
  (dmesg 2>/dev/null || sudo -n dmesg 2>/dev/null) | grep -iE "EXT4-fs \((mmcblk|nvme|sd)" | tail -3
  echo "datos_libre_mb $(python3 -c 'import os; s=os.statvfs("/"); print(s.f_bavail * s.f_frsize // 1048576)')"
  echo "### camara"
  echo "argus_socket $(stat -c %F /tmp/argus_socket 2>/dev/null || echo 'no existe')"
  command -v systemctl > /dev/null && echo "nvargus-daemon $(systemctl is-enabled nvargus-daemon 2>&1) $(systemctl is-active nvargus-daemon 2>&1)"
  command -v systemctl > /dev/null && echo "NetworkManager-wait-online $(systemctl is-enabled NetworkManager-wait-online 2>&1)"
  echo "### reloj"
  if command -v timedatectl > /dev/null; then timedatectl 2>&1 | sed 's/^ *//'; else date; fi
  ls /dev/rtc* 2>/dev/null | sed 's/^/rtc /'
  echo "### fin"
} > "$SAL" 2>&1
cat "$SAL"
echo "→ $SAL"
