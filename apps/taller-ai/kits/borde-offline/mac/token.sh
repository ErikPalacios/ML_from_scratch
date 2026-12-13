#!/usr/bin/env bash
# El token (*bearer token*) que comparten el receptor de tu Mac y el enviador de la Jetson: 32 bytes al azar (secrets de Python),
# en ~/dojo-b6/secretos/token con permisos 600 (solo tú lo lees). Nunca se imprime, nunca va al repo ni al zip, nunca en una
# variable de entorno: en la Jetson se monta como archivo de solo lectura (/run/secretos/token:ro). En tu Mac.
#   bash mac/token.sh                 # lo crea si no existe (si existe, no lo toca)
#   bash mac/token.sh --nuevo         # uno nuevo (rotar): después --llevar y reinstalar el enviador (jetson/servicio.sh instalar)
#   bash mac/token.sh --llevar        # lo copia por SSH a ~/dojo/offline/secretos/token de la Jetson (permisos 600)
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
DIR="${DOJO_B6:-$HOME/dojo-b6}/secretos"; T="$DIR/token"; HOST="${DOJO_HOST:-$(leer HOST_SSH)}"
umask 077
mkdir -p "$DIR"; chmod 700 "$DIR"
case "${1:-}" in
  --nuevo) rm -f "$T" ;;
  --llevar)
    [ -f "$T" ] || { echo "✗ no hay token: bash mac/token.sh"; exit 1; }
    ssh "$HOST" 'umask 077; mkdir -p ~/dojo/offline/secretos && chmod 700 ~/dojo/offline/secretos && cat > ~/dojo/offline/secretos/token && chmod 600 ~/dojo/offline/secretos/token && stat -c "%a %s B" ~/dojo/offline/secretos/token' < "$T"
    echo "✓ token en $HOST:~/dojo/offline/secretos/token (el mismo que $T; no se imprimió)"
    exit 0 ;;
  "") ;;
  *) echo "no entiendo «$1»"; exit 2 ;;
esac
if [ ! -f "$T" ]; then
  python3 -c 'import secrets, sys; sys.stdout.write(secrets.token_urlsafe(32) + "\n")' > "$T"
  echo "✓ token nuevo en $T"
else
  echo "✓ ya hay token en $T (bash mac/token.sh --nuevo para cambiarlo)"
fi
chmod 600 "$T"
echo "   permisos $(stat -f %Lp "$T" 2>/dev/null || stat -c %a "$T") · $(wc -c < "$T" | tr -d ' ') bytes (el token no se muestra)"
