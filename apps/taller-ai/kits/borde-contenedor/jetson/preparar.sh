#!/usr/bin/env bash
# Solo revisa (no instala ni cambia nada) que la Jetson esté lista para correr la banda en un contenedor. ≈ 5 s. Sin sudo.
#   ssh jetson-dojo 'bash ~/dojo/contenedor/preparar.sh'
# Deja ~/dojo/contenedor/capturas/preparar.txt: Docker (versión, runtimes, cgroup), tu usuario en el grupo docker, los .csv que
# el runtime de NVIDIA monta en cada contenedor (/etc/nvidia-container-runtime/host-files-for-container.d/), los paquetes de
# NVIDIA para contenedores, nvargus-daemon y su socket, la estación 3 (~/dojo/camara/), lugar en disco y memoria.
set -uo pipefail
export LC_ALL=C.UTF-8 2>/dev/null || true
AQUI="$(cd "$(dirname "$0")" && pwd)"
CSV=/etc/nvidia-container-runtime/host-files-for-container.d
SAL="$AQUI/capturas/preparar.txt"; mkdir -p "$AQUI/capturas"
DOCKER="${DOJO_DOCKER:-docker}"
ok() { echo "✓ $*"; }
no() { echo "✗ $*"; MAL=$((MAL + 1)); }
MAL=0
{
  echo "# preparar | preparar.sh v1 | $(date -Iseconds) | host $(hostname)"
  echo
  echo "### l4t"
  head -1 /etc/nv_tegra_release 2>/dev/null || echo "(no hay /etc/nv_tegra_release: ¿es una Jetson?)"
  uname -srm
  echo "### version"
  $DOCKER version --format 'cliente {{.Client.Version}} (API {{.Client.APIVersion}}){{"\n"}}servidor {{.Server.Version}} (API {{.Server.APIVersion}}, {{.Server.Os}}/{{.Server.Arch}})' 2>&1
  echo "### info"
  $DOCKER info 2>&1 | grep -E "Server Version|Storage Driver|Cgroup|Runtimes|Default Runtime|Docker Root Dir|Insecure Registries|^ +[0-9.]+:[0-9]+$|127.0.0.0|WARNING" | sed 's/^ *//'
  echo "### grupos"
  id
  echo "### csv"
  if [ -d "$CSV" ]; then
    ls -l "$CSV"
    for f in "$CSV"/*.csv; do
      [ -f "$f" ] || continue
      echo "== $(basename "$f"): $(grep -c . "$f") líneas ($(cut -d, -f1 "$f" | sort | uniq -c | awk '{printf "%s %s · ", $2, $1}' | sed 's/ · $//'))"
      head -3 "$f"
    done
  else
    echo "no existe $CSV"
  fi
  echo "### paquetes"
  dpkg-query -W -f='${Package} ${Version}\n' docker.io docker-ce nvidia-docker2 nvidia-container-runtime nvidia-container-toolkit \
    libnvidia-container0 libnvidia-container-tools nvidia-container-csv-cuda nvidia-container-csv-cudnn nvidia-container-csv-tensorrt \
    nvidia-container-csv-visionworks python3-libnvinfer 2>&1 | sed 's/^dpkg-query: no packages found matching /no está: /'
  echo "### daemon-json"
  cat /etc/docker/daemon.json 2>/dev/null || echo "(no hay /etc/docker/daemon.json)"
  echo "### argus"
  echo "nvargus-daemon $(systemctl is-active nvargus-daemon 2>/dev/null || echo '?')"
  ls -l /tmp/argus_socket 2>&1
  echo "### disco"
  df -h / 2>/dev/null | tail -1
  echo "docker $($DOCKER info --format '{{.DockerRootDir}}' 2>/dev/null) · imágenes: $($DOCKER images --format '{{.Repository}}:{{.Tag}} {{.Size}}' 2>/dev/null | tr '\n' ' ')"
  echo "### memoria"
  grep -E "^(MemTotal|MemAvailable|SwapTotal|SwapFree):" /proc/meminfo
  echo "### revisar"
  command -v "$DOCKER" > /dev/null && ok "docker: $($DOCKER version --format '{{.Server.Version}}' 2>/dev/null || echo 'el cliente está, el servidor no responde')" || no "docker no está (JetPack lo trae: sudo apt install nvidia-docker2)"
  $DOCKER info 2>/dev/null | grep -q "Runtimes:.*nvidia" && ok "el runtime nvidia está en docker info" || no "docker info no muestra el runtime nvidia: sin él, --runtime nvidia falla (nvidia-docker2 / nvidia-container-runtime)"
  id -nG | tr ' ' '\n' | grep -qx docker && ok "$(id -un) está en el grupo docker" || no "$(id -un) no está en el grupo docker: sudo usermod -aG docker $(id -un) y entra otra vez por SSH"
  for c in l4t cuda cudnn tensorrt; do
    [ -f "$CSV/$c.csv" ] && ok "$c.csv ($(grep -c . "$CSV/$c.csv") líneas)" || no "falta $CSV/$c.csv: sin él, ese pedazo de JetPack no entra al contenedor"
  done
  [ "$(systemctl is-active nvargus-daemon 2>/dev/null)" = active ] && ok "nvargus-daemon activo" || no "nvargus-daemon no está activo: la cámara no se abre ni fuera ni dentro del contenedor"
  [ -f ~/dojo/camara/camara.py ] && ok "estación 3 en ~/dojo/camara/" || no "falta ~/dojo/camara/camara.py (estación 3): sobrecosto.sh la corre fuera del contenedor"
  LIBRE=$(df -Pm / | awk 'NR == 2 {print $4}')
  [ "${LIBRE:-0}" -ge 3000 ] && ok "disco: $LIBRE MB libres en / (la imagen descomprimida ≈ 0.8–1.1 GB)" || no "disco: $LIBRE MB libres en /: docker load necesita ≈ 3 GB holgados"
  echo "problemas $MAL"
  echo "### fin"
} > "$SAL" 2>&1
sed -n '/^### revisar/,/^### fin/p' "$SAL" | sed '1d;$d'
echo "→ $SAL"
exit 0
