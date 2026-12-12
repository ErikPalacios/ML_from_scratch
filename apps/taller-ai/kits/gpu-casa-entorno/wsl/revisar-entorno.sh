#!/usr/bin/env bash
# Lee la laptop desde WSL, los dos lados (Linux y Windows), y deja todo en ~/dojo/entorno-crudo.txt. SOLO LEE: no instala,
# no arranca ni cambia nada (el único contenedor que corre es ubuntu:24.04 con nvidia-smi, y se borra al salir).
#
#   desde tu Mac:  ssh -t laptop-dojo 'bash ~/dojo/wsl/revisar-entorno.sh'          (≈ 30 s; -t porque pide sudo una vez)
#   en la laptop:  bash ~/dojo/wsl/revisar-entorno.sh [puerto] [salida]
#
# Una sección «### nombre» por fuente; la lee pipeline/revisar.py en tu Mac. Lo de Windows se lee desde WSL (interop:
# powershell.exe, powercfg.exe, netsh.exe, wsl.exe) y se deja en ASCII: sin \r, sin los ceros del UTF-16 de wsl.exe y sin
# acentos (en un Windows en español, powercfg los escribe en otra codificación; revisar.py solo usa los números).
set -uo pipefail
PUERTO="${1:-2222}"
SALIDA="${2:-$HOME/dojo/entorno-crudo.txt}"
mkdir -p "$(dirname "$SALIDA")"
: > "$SALIDA"

win() { (cd /mnt/c && "$@" 2>&1) | tr -d '\r\000' | LC_ALL=C tr -cd '\11\12\40-\176'; }
seccion() { local n="$1"; shift; { echo "### $n"; "$@" 2>&1; echo; } >> "$SALIDA"; }

echo "Pido sudo una vez: lo usa «sshd -T», que dice la configuración que de verdad usa sshd."
sudo -v || echo "(sin sudo: la sección sshd va a decir que no pudo leer sshd -T)"

echo "# entorno-crudo | revisar-entorno.sh v1 | $(date -Iseconds) | $(hostname)" >> "$SALIDA"
echo >> "$SALIDA"

leer_red() { wslinfo --networking-mode 2>&1 || echo "(sin wslinfo)"; echo "ip $(hostname -I)"; }
leer_wslconfig() {
  local perfil f
  perfil="$(win cmd.exe /c 'echo %UserProfile%' | tail -1)"
  f="$(wslpath -u "$perfil")/.wslconfig"
  echo "archivo $f"
  if [ -f "$f" ]; then tr -d '\r' < "$f"; else echo "(no existe)"; fi
}
leer_smi() {
  command -v nvidia-smi || echo "(no hay nvidia-smi en el PATH)"
  nvidia-smi --query-gpu=name,memory.total,compute_cap,driver_version --format=csv,noheader
}
leer_libcuda() {
  local f hay=no
  for f in /usr/lib/wsl/lib/libcuda.so* /usr/lib/wsl/lib/nvidia-smi; do [ -e "$f" ] && { basename "$f"; hay=si; }; done
  [ "$hay" = si ] || echo "(no está /usr/lib/wsl/lib/libcuda.so)"
}
leer_paquetes() {
  dpkg-query -W -f='${Status} ${Package} ${Version}\n' 'nvidia-driver-*' 'nvidia-dkms-*' 'cuda-drivers*' 'nvidia-utils-*' 2>/dev/null \
    | grep '^install ok installed' || echo "(ninguno)"
}
leer_docker() {
  command -v docker >/dev/null || { echo "(no hay docker)"; return; }
  docker version --format 'server {{.Server.Version}}'
  docker info --format 'os {{.OperatingSystem}}'
  docker info --format 'runtimes {{range $k, $v := .Runtimes}}{{$k}} {{end}}'
}
leer_toolkit() { command -v nvidia-ctk >/dev/null && nvidia-ctk --version | head -1 || echo "(no hay nvidia-ctk)"; }
leer_gpu_contenedor() {
  command -v docker >/dev/null || { echo "(no hay docker)"; return; }
  docker run --rm --gpus all ubuntu:24.04 nvidia-smi --query-gpu=name,driver_version --format=csv,noheader 2>&1 | tail -3
}
leer_sshd() {
  ss -tlnH "sport = :$PUERTO" | sed 's/^/escucha /'
  local t
  t="$(sudo -n sshd -T 2>&1)"
  if echo "$t" | grep -qi '^port '; then
    echo "$t" | grep -Ei '^(port|passwordauthentication|pubkeyauthentication|kbdinteractiveauthentication|permitrootlogin) '
  else   # sin sudo, o «Missing privilege separation directory»: lo que dicen los archivos (el primer valor de cada opción manda)
    echo "(sshd -T no respondió: $(echo "$t" | head -1))"
    grep -hiE '^\s*(port|passwordauthentication|pubkeyauthentication|kbdinteractiveauthentication|permitrootlogin)\s' \
      /etc/ssh/sshd_config.d/*.conf /etc/ssh/sshd_config 2>/dev/null | sed 's/^/archivo /'
  fi
}
leer_llaves() {
  stat -c '%a %n' ~/.ssh ~/.ssh/authorized_keys
  echo "llaves $(grep -c '^ssh-' ~/.ssh/authorized_keys 2>/dev/null || echo 0)"
}
leer_firewall() {
  # shellcheck disable=SC2016  # el $r es de PowerShell, no de bash
  win powershell.exe -NoProfile -Command '$r = Get-NetFirewallHyperVRule -Name WSL-SSH -ErrorAction SilentlyContinue; if ($r) { $r | Select-Object Name,Enabled,Direction,Action,Protocol,LocalPorts | Format-List } else { "(sin regla WSL-SSH de Hyper-V)" }'
}
leer_energia() {   # $1 $2: el subgrupo y el ajuste. Las dos últimas líneas con 0x… son el índice en corriente (AC) y en batería (DC)
  win powercfg.exe /q SCHEME_CURRENT "$1" "$2" | grep -E '0x[0-9a-fA-F]{8} *$' | tail -2
}

seccion os-release grep -E '^(PRETTY_NAME|VERSION_ID)=' /etc/os-release
seccion kernel uname -r
seccion wsl-version win wsl.exe --version
seccion systemd ps -p 1 -o comm=
seccion red leer_red
seccion wslconfig leer_wslconfig
seccion nvidia-smi leer_smi
seccion libcuda leer_libcuda
seccion paquetes-nvidia leer_paquetes
seccion docker leer_docker
seccion toolkit leer_toolkit
seccion gpu-en-contenedor leer_gpu_contenedor
seccion sshd leer_sshd
seccion llaves leer_llaves
seccion firewall leer_firewall
seccion portproxy win netsh.exe interface portproxy show v4tov4
seccion "energia STANDBYIDLE" leer_energia SUB_SLEEP STANDBYIDLE
seccion "energia HIBERNATEIDLE" leer_energia SUB_SLEEP HIBERNATEIDLE
seccion "energia LIDACTION" leer_energia SUB_BUTTONS LIDACTION
seccion memoria free -m
seccion uptime cat /proc/uptime
echo "### fin" >> "$SALIDA"

echo "Listo: $SALIDA ($(grep -c '^### ' "$SALIDA") secciones). En tu Mac: scp laptop-dojo:~/dojo/entorno-crudo.txt entrada/"
