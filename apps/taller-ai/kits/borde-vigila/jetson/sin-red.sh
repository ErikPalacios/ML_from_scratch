#!/usr/bin/env bash
# Corta SOLO el camino de la Jetson al receptor de tu Mac por unos minutos, y lo vuelve a abrir. Deja capturas/sin-red.txt.
#   ssh -t jetson-dojo 'sudo -v && bash ~/dojo/vigila/sin-red.sh 20'   # desde tu Mac: 20 min (sudo pide tu contraseña: -t)
#   bash ~/dojo/vigila/sin-red.sh 3                                     # en la Jetson: 3 min (10 si no dices)
# Una regla de iptables rechaza lo que sale hacia <ip de tu Mac>:<puerto del receptor>. Tu SSH (puerto 22) sigue: no te quedas
# afuera. La regla la quita, a los N min, un proceso de ROOT que el script deja al empezar (sudo -b, con tu sudo recién
# validado), aunque cierres la terminal o se corte tu SSH. Tiene que ser así: el sudo de Ubuntu 18.04 (1.8.21) recuerda tu
# contraseña solo 15 min (timestamp_timeout) y por terminal (tty_tickets); un «sudo iptables -D» a los 20 min ya no la
# tendría, y uno suelto con nohup, sin terminal, nunca. Mientras: la banda sigue, los eventos y las métricas se juntan en buffer.db, y en tu Mac Silencio dispara a
# los SILENCIO_S. Al volver: llega el atraso, con su hora de origen.
set -uo pipefail
source "$(dirname "$0")/comun.sh"
MIN="${1:-10}"
URL="$(cat "${DOJO_OFFLINE_DIR:-$AQUI/../offline}/receptor.url" 2>/dev/null)"
HOSTPORT="${URL#*://}"; HOSTPORT="${HOSTPORT%%/*}"; IP="${HOSTPORT%:*}"; PUERTO="${HOSTPORT##*:}"
[ -n "$IP" ] && [ -n "$PUERTO" ] || { echo "✗ no sé a dónde manda el enviador (~/dojo/offline/receptor.url)"; exit 1; }
REGLA=(OUTPUT -d "$IP" -p tcp --dport "$PUERTO" -j REJECT --reject-with tcp-reset)
SAL="$(salida sin-red)"
quitar() {   # al final no hace falta: ya la quitó el proceso de root. Con Ctrl-C, antes de tiempo: con sudo si se puede
  sudo -n iptables -D "${REGLA[@]}" 2> /dev/null && return 0
  [ "${1:-}" = mano ] && [ -t 0 ] && sudo iptables -D "${REGLA[@]}" 2> /dev/null && return 0
  [ "${1:-}" = mano ] && echo "  (no pude quitarla: la quita el proceso de root a los $MIN min de empezar)"
  return 0
}
exec 3>&1   # la terminal: los ✗ de adentro se ven aunque la captura vaya a $SAL
{
  cabecera sin-red sin-red.sh
  echo "### corte"
  echo "regla iptables -I ${REGLA[*]}"
  sudo iptables -I "${REGLA[@]}" || { m="✗ iptables falló: ¿empezaste con ssh -t jetson-dojo 'sudo -v && …'?"; echo "$m"; echo "$m" >&3; exit 1; }
  # el que la quita: root, en segundo plano, en su propia sesión (setsid: ni Ctrl-C ni cerrar SSH lo matan) y sin
  # necesitar que sudo siga recordando tu contraseña
  sudo -n -b setsid sh -c "sleep $((MIN * 60)); iptables -D ${REGLA[*]} 2>/dev/null" > /dev/null 2>&1 \
    || { sudo -n iptables -D "${REGLA[@]}"; m="✗ no pude dejar el que la quita solo: no corté nada"; echo "$m"; echo "$m" >&3; exit 1; }
  echo "desde $(fecha) epoch $(date +%s)"
  echo "minutos $MIN"
} > "$SAL" 2>&1
cat "$SAL"
trap 'quitar mano; echo "hasta $(fecha) epoch $(date +%s) (cortado a mano)" >> "$SAL"; exit 1' INT TERM
for i in $(seq "$MIN" -1 1); do
  docker exec "$CE" sh -c 'python3 -c "import json; d=json.load(open(\"/datos/enviador.json\")); print(\"atraso eventos\", d.get(\"atraso\"), \"· métricas\", d.get(\"atraso_metricas\"))"' 2>/dev/null \
    | sed "s/^/  faltan $i min · /" | tee -a "$SAL"
  sleep 60
done
quitar
{
  echo "hasta $(fecha) epoch $(date +%s)"
  echo "### regreso"
  for _ in 1 2 3 4 5 6; do
    sleep 20
    docker exec "$CE" sh -c 'cat /datos/enviador.json 2>/dev/null' 2>&1 | head -c 400; echo
  done
  echo "### fin"
} >> "$SAL" 2>&1
tail -4 "$SAL"
echo "→ $SAL · en tu Mac: python3 pipeline/huecos.py dice «red» en ese rango"
