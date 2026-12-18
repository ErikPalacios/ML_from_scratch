#!/usr/bin/env bash
# Arranque de Entreno en Windows, dentro de WSL2 (Ubuntu). También sirve en Ubuntu nativo.
# Instala ffmpeg, jq y uv. Correlo desde la carpeta del kit:  bash instalar-wsl.sh
set -euo pipefail

aqui="$(cd "$(dirname "$0")" && pwd)"
case "$aqui" in
  /mnt/*)
    echo "El kit está en el disco de Windows ($aqui)."
    echo "Ahí todo corre lento y con permisos raros. Cópialo a tu carpeta de Linux y corre el script desde ahí:"
    echo "  cp -r \"$aqui\" ~/entreno && cd ~/entreno && bash instalar-wsl.sh"
    exit 1
    ;;
esac

if ! command -v apt-get >/dev/null; then
  echo "Este script es para Ubuntu (WSL2). En la Mac: brew install uv ffmpeg jq"
  exit 1
fi

echo "1/3  ffmpeg, jq y curl con apt (te pide tu contraseña de Ubuntu)…"
sudo apt-get update -qq
sudo apt-get install -y -qq ffmpeg jq curl ca-certificates

echo "2/3  uv…"
if ! command -v uv >/dev/null && [ ! -x "$HOME/.local/bin/uv" ]; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="$HOME/.local/bin:$PATH"

echo "3/3  revisando…"
ffmpeg -hide_banner -version | head -n 1
jq --version
uv --version
if ffmpeg -hide_banner -h full 2>/dev/null | grep -q -- "-display_rotation"; then
  echo "ffmpeg sabe escribir la rotación de los videos (-display_rotation)."
else
  echo "Ojo: este ffmpeg es viejo (no trae -display_rotation); los videos rotados usan la etiqueta rotate."
fi

echo
echo "Listo. Abre una terminal nueva (o corre: source ~/.bashrc) y luego:"
echo "  cd \"$aqui\" && uv run entreno hoy"
