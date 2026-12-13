#!/usr/bin/env bash
# Solo revisa (no instala ni cambia nada) lo que la estación 7 necesita de la Jetson. ≈ 10 s. Deja capturas/preparar.txt.
#   bash ~/dojo/ota/preparar.sh
# Que la estación 6 esté (~/dojo/offline: decision-b5.json, el token, receptor.url), la imagen, los volúmenes (el de modelos
# es nuevo), la memoria (MemAvailable con la banda corriendo: decide si construir cabe en caliente o pide ventana), si Docker
# cambia el tope de memoria en caliente (docker update: lo usan la sombra y la ventana) y lo libre en la microSD (dos
# ranuras de ≈ 99 MB y sus engines de ≈ 49 MB).
set -uo pipefail
source "$(dirname "$0")/comun.sh"
SAL="$(salida preparar)"
{
  cabecera preparar preparar.sh
  echo "### estacion6"
  for f in decision-b5.json caso.env receptor.url secretos/token imagen.txt; do
    if [ -f "$OFF/$f" ]; then echo "ok $OFF/$f"; else echo "falta $OFF/$f"; fi
  done
  echo "imagen_b6 $(cat "$OFF/imagen.txt" 2>/dev/null || echo '-')"
  echo "### imagen"
  echo "imagen ${IMG:-(falta imagen.txt: jalar.sh la deja)}"
  [ -n "$IMG" ] && docker image inspect -f 'id {{.Id}}{{"\n"}}arquitectura {{.Os}}/{{.Architecture}}{{"\n"}}bytes {{.Size}}' "$IMG" 2>&1
  [ -n "$IMG" ] && docker run --rm --entrypoint python3 "$IMG" -c 'import sys; sys.path.insert(0, "/opt/dojo/ota"); import ranuras, criterio; print("ota", ranuras.VERSION, "· criterio", "con evaluar_sombra" if hasattr(criterio, "evaluar_sombra") else "INCOMPLETO")' 2>&1 | tail -1
  echo "### volumenes"
  for v in "$VOL_MOTORES" "$VOL_DATOS" "$VOL_MODELOS"; do echo "volumen $v $(docker volume inspect -f '{{.Mountpoint}}' "$v" 2>/dev/null || echo 'no existe (lo crea el primer uso)')"; done
  echo "### banda"
  docker inspect -f 'contenedor {{.Name}} {{.State.Status}} salud={{if .State.Health}}{{.State.Health.Status}}{{else}}-{{end}} imagen={{.Config.Image}} memoria={{.HostConfig.Memory}} restart={{.HostConfig.RestartPolicy.Name}}' "$CB" 2>&1
  echo "### memoria"
  grep -E "^(MemTotal|MemAvailable|SwapTotal|SwapFree):" /proc/meminfo
  echo "necesita_construir_mb $(( $(val WORKSPACE_MIB) + $(val RESERVA_CONSTRUIR_MIB) ))"
  echo "cgroup $(stat -fc %T /sys/fs/cgroup 2>/dev/null || echo '?') · docker $(docker info --format '{{.CgroupDriver}} cgroup v{{.CgroupVersion}}' 2>&1)"
  echo "### disco"
  df -h / | tail -1
  echo "libre_mb $(python3 -c 'import os; s=os.statvfs("/"); print(s.f_bavail * s.f_frsize // 1048576)')"
  echo "### fin"
} > "$SAL" 2>&1
cat "$SAL"
echo "→ $SAL"
