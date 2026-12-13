#!/usr/bin/env bash
# Cómo va la vigilancia en la Jetson, sin tocar nada. Segundos. Deja capturas/estado.txt.
#   bash ~/dojo/vigila/estado.sh
# Los contenedores, el latido del vigía, cuántos registros de métricas hay en buffer.db (y cuántos sin mandar), lo que dice el
# enviador (enviador.json: atraso de eventos y de métricas) y el último registro tal cual.
set -uo pipefail
source "$(dirname "$0")/comun.sh"
SAL="$(salida estado)"
{
  cabecera estado estado.sh
  echo "### contenedores"
  for c in "$CB" "$CE"; do
    docker inspect -f '{{.Name}} {{.State.Status}} salud={{if .State.Health}}{{.State.Health.Status}}{{else}}-{{end}} desde={{.State.StartedAt}} reinicios={{.RestartCount}} imagen={{.Config.Image}}' "$c" 2>&1
  done
  echo "### vigia"
  docker exec "$CB" sh -c 'cat /dev/shm/dojo-vigia.vivo 2>/dev/null || echo "sin latido"' 2>&1
  echo "### metricas"
  docker exec "$CB" python3 -c '
import json, sqlite3
db = sqlite3.connect("file:/datos/buffer.db?mode=ro", uri=True)
n, sin, b = db.execute("SELECT COUNT(*), SUM(enviado IS NULL), SUM(LENGTH(json)) FROM metricas").fetchone()
print("registros {} · sin_enviar {} · bytes {}".format(n, sin or 0, b or 0))
u = db.execute("SELECT json FROM metricas ORDER BY n DESC LIMIT 1").fetchone()
print("### ultimo")
print(u[0] if u else "(ninguno todavía)")' 2>&1
  echo "### enviador"
  docker exec "$CE" sh -c 'cat /datos/enviador.json 2>/dev/null' 2>&1 | head -c 1500; echo
  echo "### logs_banda"
  docker logs --tail 6 "$CB" 2>&1
  echo "### fin"
} > "$SAL" 2>&1
grep -vE "^\{" "$SAL" | head -30
echo "→ $SAL"
