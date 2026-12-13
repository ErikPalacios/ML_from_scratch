#!/usr/bin/env bash
# El corte de luz, en dos partes. En la Jetson, con la banda corriendo como servicio (servicio.sh instalar):
#   1) bash ~/dojo/offline/despues-del-corte.sh --antes    # anota el buffer (capturas/antes-del-corte.txt). Segundos.
#      Luego DESCONECTA LA CORRIENTE de la Jetson (el cable, no «shutdown»), espera 10 s y conéctala.
#   2) Cuando vuelva a responder el SSH (≈ 1–2 min), SIN arrancar nada a mano:
#      bash ~/dojo/offline/despues-del-corte.sh             # capturas/despues-del-corte.txt. Segundos.
# Mide: cuántos segundos después de que arrancó Linux volvieron banda y enviador (sin que nadie los arrancara: --restart y
# docker.service), con relojes que no saltan: /proc/uptime menos los segundos de vida del proceso del contenedor (sin NTP ni
# pila en el RTC, la hora de la Jetson puede ir mal o saltar); si la base pasa PRAGMA integrity_check; si lo que ya estaba
# guardado (--antes) sigue ahí; si hubo un arranque nuevo (seq empieza en 1 con otro id); el socket de la cámara; si Docker no
# pudo arrancar algún contenedor (journalctl) y si ext4 recuperó su journal (dmesg).
# Ojo: RestartCount vuelve a 0 cuando arranca dockerd: después de un corte, 0 es lo normal (no dice si «volvió solo»).
set -uo pipefail
source "$(dirname "$0")/comun.sh"
if [ "${1:-}" = "--antes" ]; then
  A="$CAPT/antes-del-corte.txt"
  [ -f "$A" ] && mv "$A" "$CAPT/antes-del-corte-$(date +%Y%m%d-%H%M%S).txt"
  {
    cabecera antes-del-corte despues-del-corte.sh
    echo "### antes"
    svc revisar
    echo "### linea"
    echo "t,red,guardados,pendientes,enviados,ultimo_ok,ultimo_error"
    svc linea
    echo "### fin"
  } > "$A" 2>&1
  sync
  grep -A1 "^t,red" "$A" | tail -1
  echo "→ $A · ahora desconecta la corriente de la Jetson (el cable), espera 10 s y conéctala"
  exit 0
fi
SAL="$(salida despues-del-corte)"
{
  cabecera despues-del-corte despues-del-corte.sh
  echo "### boot"
  echo "uptime_s $(cut -d' ' -f1 /proc/uptime)"
  echo "boot_id $(cat /proc/sys/kernel/random/boot_id 2>/dev/null || echo '-')"
  command -v journalctl > /dev/null && journalctl --list-boots 2>/dev/null | tail -2
  echo "### antes"
  if [ -f "$CAPT/antes-del-corte.txt" ]; then sed -n "/^### antes/,/^### fin/p" "$CAPT/antes-del-corte.txt" | grep -v "^### "
  else echo "sin --antes (no se puede comparar lo guardado)"; fi
  echo "### contenedores"
  for c in "$CB" "$CE"; do
    I="$(docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}-{{end}} {{.RestartCount}} {{.HostConfig.RestartPolicy.Name}} {{.State.StartedAt}}' "$c" 2>&1)"
    # /proc/uptime y la vida del PID 1 del contenedor (docker-init, con --init), los dos leídos DENTRO del contenedor: el mismo
    # kernel, sin hora de pared. desde_boot_s = cuántos segundos después de arrancar Linux arrancó el contenedor.
    M="$(docker exec "$c" sh -c 'echo $(cut -d" " -f1 /proc/uptime) $(ps -o etimes= -p 1)' 2>/dev/null)"
    D="$(python3 -c "u, e = '$M'.split()[:2]; print('%.1f' % (float(u) - float(e)))" 2>/dev/null)"
    echo "$c $(echo "$I" | awk '{print "estado=" $1 " salud=" $2 " reinicios=" $3 " restart=" $4 " desde=" $5}') vida_s=$(echo "$M" | awk '{print $2}') desde_boot_s=${D:-?}"
  done
  echo "### camara"
  echo "argus_socket $(stat -c %F /tmp/argus_socket 2>/dev/null || echo 'no existe')"
  echo "### systemd"
  if command -v systemctl > /dev/null; then
    for u in docker containerd nvargus-daemon; do echo "$u $(systemctl is-enabled $u 2>&1) $(systemctl is-active $u 2>&1)"; done
    echo "failed_to_start $(journalctl -u docker -b 2>/dev/null | grep -ci 'failed to start container')"
  else echo "sin systemd (no es la Jetson)"; fi
  echo "### buffer"
  R="$(svc revisar)"
  [ -z "$R" ] && { sleep 5; R="$(svc revisar)"; }      # recién arrancado: una segunda vuelta
  echo "${R:-✗ servicio.py revisar no respondió (código $?)}"
  echo "### ext4"
  (dmesg 2>/dev/null || sudo -n dmesg 2>/dev/null) | grep -iE "EXT4-fs.*(recover|orphan|error|mounted)" | tail -8
  echo "### logs_banda"
  docker logs "$CB" 2>&1 | grep -A14 "^### banda" | tail -15
  echo "### fin"
} > "$SAL" 2>&1
sed -n '/^### contenedores/,/^### camara/p' "$SAL" | grep -v "^###"
echo "→ $SAL"
