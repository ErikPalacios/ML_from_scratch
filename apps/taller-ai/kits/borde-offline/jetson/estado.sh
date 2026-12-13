#!/usr/bin/env bash
# Cómo va la banda, en una pantalla (no escribe capturas). En la Jetson: bash ~/dojo/offline/estado.sh
set -uo pipefail
source "$(dirname "$0")/comun.sh"
for c in "$CB" "$CE"; do
  docker inspect -f '{{.Name}}: {{.State.Status}}{{if .State.Health}} ({{.State.Health.Status}}){{end}} · desde {{.State.StartedAt}} · reinicios {{.RestartCount}} · restart={{.HostConfig.RestartPolicy.Name}}' "$c" 2>&1
done
echo "t,red,guardados,pendientes,enviados,ultimo_ok,ultimo_error"
svc linea
svc revisar | python3 -c '
import json, sys
d = json.loads(sys.stdin.read())
c, r = d["contar"], d["revisar"]
print("buffer {} MB · libre {} MB · fotos {} ({} sin mandar) · el pendiente más viejo: hace {} s · integrity_check {} · synchronous {}".format(
    c["buffer_mb"], c["libre_mb"], c["fotos"], c["fotos_pendientes"], c["mas_viejo_pendiente_s"], r["integrity_check"], r["synchronous"]))'
docker logs --tail 3 "$CB" 2>&1 | sed 's/^/banda: /'
docker logs --tail 3 "$CE" 2>&1 | sed 's/^/enviador: /'
