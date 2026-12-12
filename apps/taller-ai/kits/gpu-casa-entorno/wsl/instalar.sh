#!/usr/bin/env bash
# Docker Engine y el NVIDIA Container Toolkit dentro de WSL (Ubuntu 24.04), con las versiones fijas de esta estación.
# Pide tu contraseña de Linux (sudo). Se puede volver a correr: lo que ya está, se queda.
#
#   desde tu Mac:  ssh -t laptop-dojo 'bash ~/dojo/wsl/instalar.sh'        (≈ 5 a 10 min, según tu internet)
#
# Los comandos son los de la documentación oficial, revisada el 2026-12-12:
#   Docker Engine:   https://docs.docker.com/engine/install/ubuntu/   (29.10.2)
#   Toolkit:         https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html  (1.20.2)
# El driver de NVIDIA NO se instala aquí: va solo en Windows. Dentro de WSL, la GPU llega por /usr/lib/wsl/lib.
set -euo pipefail
DOCKER_VERSION="5:29.10.2-1~ubuntu.24.04~noble"
NVIDIA_CONTAINER_TOOLKIT_VERSION="1.20.2-1"

# shellcheck disable=SC1091  # el archivo existe en la laptop, no en la Mac
. /etc/os-release
[ "$VERSION_ID" = "24.04" ] || { echo "✗ esto es $PRETTY_NAME; la rama usa Ubuntu 24.04 (wsl --install -d Ubuntu-24.04)"; exit 1; }
if command -v docker >/dev/null && docker info --format '{{.OperatingSystem}}' 2>/dev/null | grep -q 'Docker Desktop'; then
  echo "✗ este docker es el de Docker Desktop. Docker pide no tener los dos: o desinstalas Docker Desktop, o sigues con él"
  echo "  (la alternativa de la página) y no corres este script."
  exit 1
fi
if dpkg-query -W -f='${Status}\n' 'nvidia-driver-*' 2>/dev/null | grep -q 'install ok installed'; then
  echo "✗ hay un driver de NVIDIA para Linux instalado DENTRO de WSL: rompe la GPU. Quítalo primero:"
  echo "  sudo apt-get purge -y 'nvidia-driver-*' 'nvidia-dkms-*' && sudo apt-get autoremove -y"
  exit 1
fi

echo "== 1/4 · Docker: quitar paquetes que chocan (docker.io de Ubuntu, podman-docker…)"
# shellcheck disable=SC2046  # la lista va separada a propósito
sudo apt-get remove -y $(dpkg --get-selections docker.io docker-compose docker-compose-v2 docker-doc docker-buildx podman-docker containerd runc 2>/dev/null | cut -f1) || true

echo "== 2/4 · Docker Engine $DOCKER_VERSION"
sudo apt-get update -q
sudo apt-get install -y -q ca-certificates curl gnupg2
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null <<FUENTE
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${UBUNTU_CODENAME:-$VERSION_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
FUENTE
sudo apt-get update -q
sudo apt-get install -y -q "docker-ce=$DOCKER_VERSION" "docker-ce-cli=$DOCKER_VERSION" containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"

echo "== 3/4 · NVIDIA Container Toolkit $NVIDIA_CONTAINER_TOOLKIT_VERSION"
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --batch --yes --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list \
  | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
  | sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list > /dev/null
sudo apt-get update -q
sudo apt-get install -y -q "nvidia-container-toolkit=$NVIDIA_CONTAINER_TOOLKIT_VERSION" "nvidia-container-toolkit-base=$NVIDIA_CONTAINER_TOOLKIT_VERSION" \
  "libnvidia-container-tools=$NVIDIA_CONTAINER_TOOLKIT_VERSION" "libnvidia-container1=$NVIDIA_CONTAINER_TOOLKIT_VERSION"

echo "== 4/4 · Docker usa el runtime de NVIDIA, y la prueba"
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
sudo docker run --rm --runtime=nvidia --gpus all ubuntu:24.04 nvidia-smi
echo
echo "✓ listo: $(docker --version) · $(nvidia-ctk --version | head -1)"
echo "  Tu usuario quedó en el grupo docker: sal de esta sesión (exit) y vuelve a entrar para usar docker sin sudo."
