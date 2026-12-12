#!/usr/bin/env bash
# El sshd de WSL en el puerto 2222, solo con llave. Se corre UNA vez, en la laptop, dentro de Ubuntu (antes de que la Mac
# pueda entrar no hay otra forma). Pide tu contraseña de Linux (sudo).
#
#   bash /mnt/c/Users/<tu-usuario-de-Windows>/Downloads/gpu-casa-entorno/wsl/sshd.sh \
#        /mnt/c/Users/<tu-usuario-de-Windows>/Downloads/laptop-dojo.pub
#
# Instala openssh-server, copia sshd-dojo.conf a /etc/ssh/sshd_config.d/10-dojo.conf, agrega tu llave PÚBLICA a
# ~/.ssh/authorized_keys (con los permisos que pide sshd) y regenera ssh.socket: en Ubuntu 24.04 el puerto lo abre systemd
# (socket activation), no sshd, así que cambiar «Port» pide daemon-reload y reiniciar ssh.socket. Se puede volver a correr.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
PUB="${1:?uso: bash sshd.sh <ruta a tu llave .pub>}"
[ -f "$PUB" ] || { echo "✗ no encuentro $PUB: copia ahí la .pub de tu Mac (la pública: la privada nunca sale de la Mac)"; exit 1; }
grep -q '^ssh-' "$PUB" || { echo "✗ $PUB no parece una llave pública de SSH (empieza con ssh-ed25519 o ssh-rsa)"; exit 1; }
grep -q 'PRIVATE KEY' "$PUB" && { echo "✗ $PUB es una llave PRIVADA: esa nunca sale de tu Mac. Copia la que termina en .pub"; exit 1; }
[ "$(ps -p 1 -o comm=)" = systemd ] || { echo "✗ systemd no es el proceso 1: en /etc/wsl.conf pon [boot] systemd=true y en Windows: wsl --shutdown"; exit 1; }

sudo apt-get update -q
sudo apt-get install -y -q openssh-server
sudo install -m 0644 "$AQUI/sshd-dojo.conf" /etc/ssh/sshd_config.d/10-dojo.conf
install -d -m 0700 ~/.ssh
touch ~/.ssh/authorized_keys && chmod 0600 ~/.ssh/authorized_keys
llave="$(tr -d '\r' < "$PUB" | head -1)"
grep -qxF "$llave" ~/.ssh/authorized_keys || echo "$llave" >> ~/.ssh/authorized_keys
sudo install -d -m 0755 /run/sshd               # con ssh.socket, esta carpeta a veces no existe hasta la primera conexión
sudo sshd -t                                   # revisa la configuración antes de reiniciar: si está mal, se detiene aquí
sudo systemctl daemon-reload
sudo systemctl enable --now ssh.socket
sudo systemctl restart ssh.socket
sleep 1
echo "--- escucha:"; ss -tlnH 'sport = :2222'
echo "--- sshd -T:"; sudo sshd -T | grep -Ei '^(port|passwordauthentication|pubkeyauthentication) '
echo "--- llaves en authorized_keys: $(grep -c '^ssh-' ~/.ssh/authorized_keys)"
echo "✓ listo. Tu IP (la de la laptop, con mirrored): $(hostname -I)"
