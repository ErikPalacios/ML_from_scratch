#!/usr/bin/env bash
# probar-ssh.sh · Dojo TrueML · IA en el borde · estación 1 «Conoce la caja»
#
# La prueba desde tu Mac, ≈ 10 s. Corre en tu Mac, en la carpeta del kit, con el bloque «Host jetson-dojo» ya en tu
# ~/.ssh/config (paso 5):
#
#   bash mac/probar-ssh.sh jetson-dojo        # deja entrada/mac-ssh.txt
#
# 1. Lo que tu ~/.ssh/config dice de ese host (ssh -G).
# 2. Que tu llave entra sin preguntar nada (BatchMode: si pidiera una contraseña, falla en vez de esperar).
# 3. Qué métodos ofrece el sshd a quien llega SIN llave: «Permission denied (publickey)» es solo llave;
#    «(publickey,password)» es que todavía acepta contraseñas. Se pregunta sin mandar ninguna contraseña.
# 4. Que root no entra, ni con tu llave.
set -uo pipefail

H="${1:-jetson-dojo}"
OUT="entrada/mac-ssh.txt"
[ -d entrada ] || { echo "Corre desde la carpeta del kit (donde está entrada/)"; exit 1; }
if [ -f "$OUT" ]; then
  mkdir -p entrada/anteriores
  mv "$OUT" "entrada/anteriores/mac-ssh-$(date +%Y%m%d-%H%M%S).txt"
  echo "(la captura anterior quedó en entrada/anteriores/)"
fi
S=(-o BatchMode=yes -o ConnectTimeout=10)
sec() { echo "### $1"; shift; "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; return 0; }
HOST="$(ssh -G "$H" | awk '/^hostname /{print $2}')"
{
  echo "# mac-ssh | probar-ssh.sh v1 | $(date -Iseconds) | host $H"
  echo
  sec "config" sh -c "ssh -G '$H' | grep -E '^(hostname|user|port|identityfile|identitiesonly) '"
  sec "llave" ssh "${S[@]}" "$H" 'id -un; hostname; head -1 /etc/nv_tegra_release; systemctl get-default'
  sec "sin-llave" ssh "${S[@]}" -o PubkeyAuthentication=no -o PreferredAuthentications=none "$H" true
  sec "root" ssh "${S[@]}" -o User=root "$H" true
  echo "### fin"
} > "$OUT"
cat "$OUT"
echo
echo "✓ $OUT (host $HOST)"
