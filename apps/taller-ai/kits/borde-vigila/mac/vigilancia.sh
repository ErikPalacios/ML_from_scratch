#!/usr/bin/env bash
# La vigilancia de la banda en tu Mac (estación 8): el stack (Prometheus, Alertmanager, Grafana), el puente y el buzón.
#   bash mac/vigilancia.sh arrancar        # docker compose up -d + el puente y el buzón en segundo plano (~/dojo-b8/*.log)
#   bash mac/vigilancia.sh parar           # todo abajo (los datos de Prometheus y Grafana se quedan en sus volúmenes)
#   bash mac/vigilancia.sh estado          # qué corre, las alertas prendidas, lo último que llegó
#   bash mac/vigilancia.sh recargar        # promtool check (config y reglas) y, si pasa, Prometheus y Alertmanager releen
#   bash mac/vigilancia.sh probar-reglas   # promtool test rules pipeline/pruebas.yml → entrada/mac-reglas.txt (REAL)
# Puertos solo en 127.0.0.1 (caso.env): Prometheus 9982, Alertmanager 9983, Grafana 9984, puente 9985, buzón 9986.
# Las pruebas (mac/probar-vigila.sh) cambian puertos y carpetas con DOJO_*. Pide Docker Desktop prendido.
set -uo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
B8="${DOJO_B8:-$HOME/dojo-b8}"
P="${DOJO_PROYECTO:-dojo-vigila}"
export DOJO_PUERTO_PROMETHEUS="${DOJO_PUERTO_PROMETHEUS:-$(leer PUERTO_PROMETHEUS)}"
export DOJO_PUERTO_ALERTMANAGER="${DOJO_PUERTO_ALERTMANAGER:-$(leer PUERTO_ALERTMANAGER)}"
export DOJO_PUERTO_GRAFANA="${DOJO_PUERTO_GRAFANA:-$(leer PUERTO_GRAFANA)}"
export DOJO_VIGILANCIA_CONF="${DOJO_VIGILANCIA_CONF:-$KIT/mac/vigilancia}"
export DOJO_REGLAS_DIR="${DOJO_REGLAS_DIR:-$KIT/pipeline}"
PUENTE="${DOJO_PUENTE_ESCUCHAR:-127.0.0.1:$(leer PUERTO_PUENTE)}"
BUZON="${DOJO_BUZON_ESCUCHAR:-127.0.0.1:$(leer PUERTO_BUZON)}"
PROM="http://127.0.0.1:$DOJO_PUERTO_PROMETHEUS"; AM="http://127.0.0.1:$DOJO_PUERTO_ALERTMANAGER"
PROMIMG="$(leer IMAGEN_PROMETHEUS)"; AMIMG="$(leer IMAGEN_ALERTMANAGER)"
compose() { docker compose -p "$P" -f "$KIT/mac/vigilancia/compose.yaml" "$@"; }
fecha() { date +%Y-%m-%dT%H:%M:%S%z; }
mkdir -p "$B8"

promtool() {   # promtool de la misma imagen de Prometheus, con tu pipeline/ y la configuración del kit montadas
  docker run --rm -v "$DOJO_REGLAS_DIR:/etc/prometheus/persona:ro" -v "$DOJO_VIGILANCIA_CONF:/etc/prometheus/dojo:ro" \
    -w /etc/prometheus/persona --entrypoint promtool "$PROMIMG" "$@"
}

vivo() { [ -f "$B8/$1.pid" ] && kill -0 "$(cat "$B8/$1.pid")" 2> /dev/null; }

lanzar() {   # nombre, comando…
  local n="$1"; shift
  if vivo "$n"; then echo "   $n ya corre (pid $(cat "$B8/$n.pid"))"; return 0; fi
  nohup "$@" >> "$B8/$n.log" 2>&1 &
  echo $! > "$B8/$n.pid"; echo "   $n arrancó (pid $!, log $B8/$n.log)"
}

detener() {
  if vivo "$1"; then kill "$(cat "$B8/$1.pid")" 2> /dev/null; echo "   $1 detenido"; fi
  rm -f "$B8/$1.pid"
}

esperar() {   # url, segundos
  for _ in $(seq 1 "${2:-60}"); do curl -fsS -o /dev/null "$1" 2> /dev/null && return 0; sleep 1; done; return 1
}

recargar() {
  echo "== promtool check config y rules"
  promtool check config /etc/prometheus/dojo/prometheus.yml 2>&1 | sed 's/^/   /' | grep -v "^   $" || true
  if ! promtool check config /etc/prometheus/dojo/prometheus.yml > /dev/null 2>&1; then
    echo "✗ prometheus.yml o tus reglas no pasan promtool: no recargo"; return 1
  fi
  docker run --rm -v "$DOJO_VIGILANCIA_CONF:/etc/alertmanager/dojo:ro" --entrypoint amtool "$AMIMG" check-config /etc/alertmanager/dojo/alertmanager.yml \
    > /dev/null 2>&1 || { echo "✗ alertmanager.yml no pasa amtool check-config: no recargo"; return 1; }
  # En Docker Desktop un bind mount puede tardar en verse: se recarga hasta que /api/v1/status/config diga lo del archivo.
  local ooo; ooo="$(grep -m1 'out_of_order_time_window' "$DOJO_VIGILANCIA_CONF/prometheus.yml" | awk '{print $2}')"
  for i in 1 2 3 4 5; do
    curl -fsS -X POST "$PROM/-/reload" > /dev/null && curl -fsS -X POST "$AM/-/reload" > /dev/null || true
    if [ -z "$ooo" ] || curl -fsS "$PROM/api/v1/status/config" | grep -q "out_of_order_time_window: $ooo"; then
      echo "✓ recargado (intento $i): out_of_order_time_window ${ooo:-(no está en el archivo)}"; return 0
    fi
    sleep 2
  done
  echo "✗ Prometheus sigue con la configuración vieja (/api/v1/status/config no dice out_of_order_time_window: $ooo)"; return 1
}

case "${1:-}" in
  arrancar)
    echo "== el stack ($P): Prometheus $PROM · Alertmanager $AM · Grafana http://127.0.0.1:$DOJO_PUERTO_GRAFANA"
    compose up -d 2>&1 | grep -v "^ *$" | sed 's/^/   /'
    esperar "$PROM/-/ready" 90 || { echo "✗ Prometheus no quedó listo"; exit 1; }
    echo "== el buzón ($BUZON) y el puente ($PUENTE)"
    DOJO_BUZON_ESCUCHAR="$BUZON" lanzar buzon python3 "$KIT/mac/buzon.py"
    DOJO_PUENTE_ESCUCHAR="$PUENTE" DOJO_PROMETHEUS="$PROM" lanzar puente python3 "$KIT/mac/puente.py"
    echo "✓ listo · Grafana: http://127.0.0.1:$DOJO_PUERTO_GRAFANA/d/dojo-banda (sin usuario, solo lectura)";;
  parar)
    detener puente; detener buzon
    compose down 2>&1 | grep -v "^ *$" | sed 's/^/   /';;
  estado)
    echo "# estado | vigilancia.sh v1 | $(fecha) | host $(hostname -s)"
    echo "### stack"; compose ps --format '{{.Service}} {{.State}} {{.Status}}' 2> /dev/null
    echo "### procesos"
    for n in puente buzon; do if vivo $n; then echo "$n corre (pid $(cat "$B8/$n.pid"))"; else echo "$n NO corre"; fi; done
    echo "### alertas"
    curl -fsS "$AM/api/v2/alerts" 2> /dev/null | python3 -c '
import json, sys
for a in json.load(sys.stdin):
    l = a["labels"]
    print(l.get("alertname"), l.get("banda", "-"), a["status"]["state"], ("calla: " + ",".join(a["status"]["inhibitedBy"])) if a["status"]["inhibitedBy"] else "")' \
      || echo "(Alertmanager no contesta)"
    echo "### contacto"
    curl -fsS "$PROM/api/v1/query" --data-urlencode 'query=time() - dojo_ultimo_contacto_timestamp_seconds' 2> /dev/null | python3 -c '
import json, sys
for r in json.load(sys.stdin)["data"]["result"]:
    print("banda {} hace {:.0f} s".format(r["metric"].get("banda"), float(r["value"][1])))' || echo "(Prometheus no contesta)";;
  recargar)
    recargar;;
  probar-reglas)
    SAL="$KIT/entrada/mac-reglas.txt"
    {
      echo "# mac-reglas | vigilancia.sh v1 | $(fecha) | host $(hostname -s)"
      echo; echo "### version"; promtool --version 2>&1 | head -1
      echo "### check"; promtool check rules reglas.yml 2>&1
      echo "### test"; promtool test rules pruebas.yml 2>&1; echo "codigo $?"
    } > "$SAL.tmp"
    mv "$SAL.tmp" "$SAL"
    sed -n '/^### test/,$p' "$SAL"
    grep -q "^codigo 0$" "$SAL";;
  *)
    sed -n '2,8p' "$0"; exit 2;;
esac
