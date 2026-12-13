#!/usr/bin/env bash
# Cómo va la OTA, en una pantalla (no escribe capturas). En la Jetson: bash ~/dojo/ota/estado.sh
set -uo pipefail
source "$(dirname "$0")/comun.sh"
docker inspect -f '{{.Name}}: {{.State.Status}}{{if .State.Health}} ({{.State.Health.Status}}){{end}} · desde {{.State.StartedAt}} · reinicios {{.RestartCount}} · salió {{.State.ExitCode}} · tope {{.HostConfig.Memory}}' "$CB" 2>&1
ota estado 2>&1 | sed -n '/^### estado/,$p'
docker exec "$CB" sh -c 'cat /dev/shm/dojo-banda.json 2>/dev/null; echo; cat /dev/shm/dojo-ota.json 2>/dev/null; echo' 2>&1 | grep -v '^$' | sed 's/^/vivo: /'
docker logs --tail 4 "$CB" 2>&1 | sed 's/^/banda: /'
