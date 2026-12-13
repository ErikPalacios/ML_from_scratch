#!/usr/bin/env bash
# Corta SOLO el camino de la Jetson al receptor de tu Mac por unos minutos, y lo vuelve a abrir. Deja capturas/sin-red.txt.
#   bash ~/dojo/vigila/sin-red.sh            # 10 min (pide sudo: iptables)
#   bash ~/dojo/vigila/sin-red.sh 3          # 3 min
# Una regla de iptables rechaza lo que sale hacia <ip de tu Mac>:<puerto del receptor>. Tu SSH (puerto 22) sigue: no te quedas
# afuera. Si cierras la terminal o se corta tu SSH, la regla se quita sola igual (un «sleep» en segundo plano con nohup, a los
# N + 1 min). Mientras: la banda sigue, los eventos y las métricas se juntan en buffer.db, y en tu Mac Silencio dispara a los
# SILENCIO_S. Al volver: llega el atraso, con su hora de origen.
set -uo pipefail
source "$(dirname "$0")/comun.sh"
MIN="${1:-10}"
URL="$(cat "${DOJO_OFFLINE_DIR:-$AQUI/../offline}/receptor.url" 2>/dev/null)"
HOSTPORT="${URL#*://}"; HOSTPORT="${HOSTPORT%%/*}"; IP="${HOSTPORT%:*}"; PUERTO="${HOSTPORT##*:}"
[ -n "$IP" ] && [ -n "$PUERTO" ] || { echo "✗ no sé a dónde manda el enviador (~/dojo/offline/receptor.url)"; exit 1; }
REGLA=(OUTPUT -d "$IP" -p tcp --dport "$PUERTO" -j REJECT --reject-with tcp-reset)
SAL="$(salida sin-red)"
quitar() { sudo iptables -D "${REGLA[@]}" 2> /dev/null; }
{
  cabecera sin-red sin-red.sh
  echo "### corte"
  echo "regla iptables -I ${REGLA[*]}"
  sudo iptables -I "${REGLA[@]}" || { echo "✗ iptables falló"; exit 1; }
  nohup sh -c "sleep $(( (MIN + 1) * 60 )); sudo iptables -D ${REGLA[*]} 2>/dev/null" > /dev/null 2>&1 &
  echo "desde $(fecha) epoch $(date +%s)"
  echo "minutos $MIN"
} > "$SAL" 2>&1
cat "$SAL"
trap 'quitar; echo "hasta $(fecha) epoch $(date +%s) (cortado a mano)" >> "$SAL"; exit 1' INT TERM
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
