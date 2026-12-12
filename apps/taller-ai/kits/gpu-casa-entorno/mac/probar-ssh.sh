#!/usr/bin/env bash
# shellcheck disable=SC2016  # los $(…) entre comillas simples corren en la laptop, no en tu Mac
# La prueba desde tu Mac, como la va a usar IA Privada 7: entrar por SSH con tu llave, pedir la GPU en un contenedor, abrir
# un túnel al puerto 8000 de la laptop, y después 2 minutos sin ninguna sesión, para ver si WSL sigue prendida.
# Deja entrada/mac-ssh.txt, que lee pipeline/revisar.py.
#
#   bash mac/probar-ssh.sh laptop-dojo        (≈ 3 min; el nombre es el Host de tu ~/.ssh/config)
#
# No instala nada en la laptop: el servidor de prueba es python3 -m http.server en 127.0.0.1:8000 (solo se ve por el túnel)
# y se apaga al terminar.
set -uo pipefail
HOST="${1:?uso: bash mac/probar-ssh.sh <Host de tu ~/.ssh/config>}"
ESPERA="${2:-120}"
cd "$(dirname "$0")/.." || exit 1
SALIDA="entrada/mac-ssh.txt"
mkdir -p entrada
T="$(mktemp)"
SSH=(ssh -o BatchMode=yes -o ConnectTimeout=10)
seccion() { local n="$1"; shift; { echo "### $n"; "$@" 2>&1; echo "[código $?]"; echo; } >> "$T"; }

echo "# mac-ssh | probar-ssh.sh v1 | $(date -Iseconds) | host $HOST | espera $ESPERA s" > "$T"
echo >> "$T"
echo "1/4 · entrar…"
seccion conexion "${SSH[@]}" "$HOST" 'echo "hostname $(hostname)"; echo "usuario $(whoami)"; echo "red $(wslinfo --networking-mode 2>/dev/null || echo ?)"; echo "uptime $(cut -d" " -f1 /proc/uptime)"'
echo "2/4 · la GPU en un contenedor…"
seccion gpu "${SSH[@]}" "$HOST" 'docker run --rm --gpus all ubuntu:24.04 nvidia-smi --query-gpu=name,driver_version --format=csv,noheader'
echo "3/4 · el túnel (8000 de la laptop → 8300 de tu Mac)…"
"${SSH[@]}" "$HOST" 'cd /tmp && (timeout 60 python3 -m http.server 8000 --bind 127.0.0.1 </dev/null >/dev/null 2>&1 &) ; sleep 1' 2>/dev/null
"${SSH[@]}" -f -N -o ExitOnForwardFailure=yes -L 8300:127.0.0.1:8000 "$HOST"
sleep 2
seccion tunel curl -s -o /dev/null -w 'http %{http_code}\n' --max-time 10 http://127.0.0.1:8300/
pkill -f "8300:127.0.0.1:8000 $HOST" 2>/dev/null
"${SSH[@]}" "$HOST" 'pkill -f "http.server 8000" || true' 2>/dev/null
echo "4/4 · $ESPERA s sin ninguna sesión abierta (si WSL se apaga, la siguiente conexión falla)…"
seccion espera sh -c "echo inicio \$(date -Iseconds); sleep $ESPERA; echo fin \$(date -Iseconds)"
seccion despues "${SSH[@]}" "$HOST" 'echo "uptime $(cut -d" " -f1 /proc/uptime)"'
echo "### fin" >> "$T"
mv "$T" "$SALIDA"
echo "Listo: $SALIDA"
grep -E '^(hostname|red|uptime|http|NVIDIA|GeForce)|^\[código [1-9]' "$SALIDA" | sed 's/^/  /'
