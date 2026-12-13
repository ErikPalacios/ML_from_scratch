#!/usr/bin/env bash
# usuario.sh · Dojo TrueML · IA en el borde · estación 1 «Conoce la caja»
#
# Corre EN LA JETSON, una vez, como el usuario con el que entraste la primera vez (el que creaste en la consola serie,
# o «jetbot» si dejaste la imagen del JetBot):
#
#   sudo bash ~/dojo/jetson/usuario.sh <usuario-nuevo> ~/dojo/jetson-dojo.pub
#
# 1. Crea tu usuario (si no existe) con los mismos grupos que el usuario que corre sudo (video, i2c, gpio… los que dan
#    acceso a la GPU, a la cámara y a los pines) y te pide su contraseña: la de sudo, que nunca viaja por la red.
# 2. Pone tu llave pública de la Mac en su ~/.ssh/authorized_keys (700 / 600).
# 3. ESPERA a que confirmes, desde OTRA terminal de tu Mac, que tu llave entra. Sin eso no sigue: si apagara las
#    contraseñas sin una llave que sirva, te quedarías fuera (te quedaría la consola serie del paso 4).
# 4. Pone las líneas de sshd-dojo.conf (solo llave, sin root) HASTA ARRIBA de /etc/ssh/sshd_config, entre «# >>> dojo»
#    y «# <<< dojo» (respaldo: sshd_config.antes-dojo), lo revisa con sshd -t y reinicia ssh. No usa sshd_config.d:
#    OpenSSH 7.6 no tiene Include en sshd_config (llegó en la 8.2), y en sshd gana el PRIMER valor que encuentra.
# 5. Bloquea la contraseña de los usuarios de fábrica que existan (jetbot, nvidia): passwd -l. No borra a nadie: los
#    servicios del JetBot siguen; solo ya no se entra con «jetbot/jetbot».
set -euo pipefail

NUEVO="${1:-}"
PUB="${2:-}"
DIR="$(cd "$(dirname "$0")" && pwd)"
CONF="$DIR/sshd-dojo.conf"
FABRICA="jetbot nvidia"

[ "$(id -u)" -eq 0 ] || { echo "Corre con sudo: sudo bash $0 <usuario-nuevo> <archivo .pub>"; exit 1; }
[ -n "$NUEVO" ] && [ -n "$PUB" ] || { echo "Uso: sudo bash $0 <usuario-nuevo> <archivo .pub>"; exit 1; }
[[ "$NUEVO" =~ ^[a-z][a-z0-9-]{1,30}$ ]] || { echo "El usuario va en minúsculas, sin espacios (por ejemplo: dojo)"; exit 1; }
case " $FABRICA " in *" $NUEVO "*) echo "«$NUEVO» es un usuario de fábrica: elige otro nombre"; exit 1;; esac
grep -q '^ssh-ed25519 ' "$PUB" || { echo "$PUB no es una llave pública ed25519 (debe empezar con «ssh-ed25519»)"; exit 1; }
grep -q 'PRIVATE KEY' "$PUB" && { echo "¡$PUB es una llave PRIVADA! No la copies a ningún lado: genera otra en tu Mac"; exit 1; }
[ -f /etc/nv_tegra_release ] || { echo "Esto no parece una Jetson (no hay /etc/nv_tegra_release)"; exit 1; }
QUIEN="${SUDO_USER:-root}"

echo "== 1. El usuario $NUEVO"
if id "$NUEVO" >/dev/null 2>&1; then
  echo "ya existe: no lo toco"
else
  adduser --gecos "" "$NUEVO"
fi
if [ "$QUIEN" != "root" ] && [ "$QUIEN" != "$NUEVO" ]; then
  GRUPOS="$(id -nG "$QUIEN" | tr ' ' '\n' | grep -vx "$QUIEN" | paste -sd, -)"
  [ -n "$GRUPOS" ] && usermod -aG "$GRUPOS" "$NUEVO"
fi
usermod -aG sudo "$NUEVO"
echo "grupos de $NUEVO: $(id -nG "$NUEVO")"

echo "== 2. Tu llave"
CASA="$(getent passwd "$NUEVO" | cut -d: -f6)"
install -d -m 700 -o "$NUEVO" -g "$NUEVO" "$CASA/.ssh"
touch "$CASA/.ssh/authorized_keys"
grep -qxF "$(cat "$PUB")" "$CASA/.ssh/authorized_keys" || cat "$PUB" >> "$CASA/.ssh/authorized_keys"
chown "$NUEVO:$NUEVO" "$CASA/.ssh/authorized_keys"
chmod 600 "$CASA/.ssh/authorized_keys"
echo "$(grep -c '^ssh-' "$CASA/.ssh/authorized_keys") llave(s) en $CASA/.ssh/authorized_keys"

echo "== 3. ¿Entra tu llave?"
IP="$(hostname -I | awk '{print $1}')"
echo "En OTRA terminal de tu Mac (deja esta abierta):"
echo "    ssh -i ~/.ssh/jetson-dojo -o IdentitiesOnly=yes $NUEVO@$IP 'id -un; hostname'"
read -r -p "¿Entró sin pedir la contraseña de $NUEVO? Escribe «si» para seguir: " R
[ "$R" = "si" ] || [ "$R" = "sí" ] || { echo "No sigo: las contraseñas siguen prendidas. Revisa la llave y vuelve a correr el script."; exit 1; }

echo "== 4. sshd: solo llave"
SSHD=/etc/ssh/sshd_config
[ -f "$SSHD.antes-dojo" ] || cp "$SSHD" "$SSHD.antes-dojo"
# Quita un bloque dojo anterior (si corres el script otra vez) y pone el de ahora hasta arriba.
sed -i '/^# >>> dojo/,/^# <<< dojo/d' "$SSHD"
{
  echo "# >>> dojo (lo puso jetson/usuario.sh; respaldo: $SSHD.antes-dojo)"
  grep -Ev '^[[:space:]]*(#|$)' "$CONF"
  echo "# <<< dojo"
  cat "$SSHD"
} > "$SSHD.nuevo"
install -m 644 "$SSHD.nuevo" "$SSHD"
rm -f "$SSHD.nuevo"
if ! sshd -t; then
  cp "$SSHD.antes-dojo" "$SSHD"
  echo "sshd -t encontró un error: dejé el sshd_config de antes y no reinicié ssh"; exit 1
fi
echo "bloque «# >>> dojo» hasta arriba de $SSHD"
systemctl restart ssh
sshd -T | grep -E '^(port|passwordauthentication|challengeresponseauthentication|pubkeyauthentication|permitrootlogin) '

echo "== 5. Los usuarios de fábrica"
for f in $FABRICA; do
  if id "$f" >/dev/null 2>&1; then passwd -l "$f"; echo "$f: contraseña bloqueada"; fi
done
echo "Listo. Desde tu Mac: ssh jetson-dojo (con el bloque de ~/.ssh/config del paso 5)."
