#!/usr/bin/env bash
# El swap de la Jetson: verlo, y cambiarlo de forma reversible para la prueba de presion.py. Corre en la Jetson, en
# ~/dojo/memoria/. Lo que cambia pide sudo (haz «sudo -v» antes, o corre por «ssh -t» para que te pida la contraseña).
#   bash ~/dojo/memoria/swap.sh ver              # swap prendido, zram, swappiness, free -m, /etc/fstab → capturas/swap-ver.txt
#   bash ~/dojo/memoria/swap.sh zram-off         # apaga zram (systemctl stop, NO disable: al reiniciar vuelve solo)
#   bash ~/dojo/memoria/swap.sh archivo          # un archivo de swap de SWAP_ARCHIVO_MB en la microSD (NO va a /etc/fstab)
#   bash ~/dojo/memoria/swap.sh quitar-archivo   # lo apaga y lo borra
#   bash ~/dojo/memoria/swap.sh zram-on          # zram de vuelta (como de fábrica)
#   bash swap.sh <orden> --simular               # solo dice qué haría, sin sudo y sin tocar nada
#
# Qué es cada cosa:
# - swap: espacio para sacar de la RAM las páginas que nadie usa en ese momento. Cuando un programa las vuelve a tocar, el kernel
#   las trae de regreso (eso tarda: es lo que mide presion.py).
# - zram: un swap que vive EN la RAM, comprimido. JetPack lo prende de fábrica con el servicio nvzramconfig (≈ la mitad de la
#   RAM, en varios /dev/zramN). Mover una página a zram es comprimirla (CPU, microsegundos) y no escribe en la microSD.
# - un archivo de swap en la microSD: más lugar, pero cada página que sale se escribe en la tarjeta (lento, y la desgasta).
# - swappiness (/proc/sys/vm/swappiness): qué tanto prefiere el kernel mandar a swap en lugar de soltar page cache.
# Seguridad (la estación no deja nada escrito en /etc): el archivo de swap NO se escribe en /etc/fstab (se va solo al
# reiniciar) y zram se apaga con «systemctl stop», que no cambia el arranque. Para volver a como estaba: quitar-archivo y
# zram-on, o reiniciar.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
CASO="$AQUI/caso.env"; [ -f "$CASO" ] || CASO="$AQUI/../caso.env"
leer() { grep -m1 "^$1=" "$CASO" 2>/dev/null | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
MB="$(leer SWAP_ARCHIVO_MB)"; MB="${MB:-2048}"
ARCHIVO="$(leer SWAP_ARCHIVO)"; ARCHIVO="${ARCHIVO:-/var/dojo-swapfile}"
SERVICIO="$(leer ZRAM_SERVICIO)"; SERVICIO="${SERVICIO:-nvzramconfig}"
ORDEN="${1:-}"; SIMULAR=0
[ "${2:-}" = "--simular" ] && SIMULAR=1
raiz() {   # un comando con permisos de root: con sudo si no eres root; con --simular, solo se dice
  if [ "$SIMULAR" = 1 ]; then echo "+ sudo $*"; return 0; fi
  if [ "$(id -u)" = 0 ]; then "$@"; else sudo -n "$@" || { echo "✗ «sudo $*» pidió contraseña: corre «sudo -v» antes (o ssh -t)"; exit 1; }; fi
}

ver() {
  echo "# swap-ver | swap.sh v1 | $(date -Iseconds) | host $(hostname)"
  echo
  echo "### swapon"; cat /proc/swaps
  echo "### zram"
  hay=0
  for d in /sys/block/zram*; do
    [ -e "$d/disksize" ] || continue; hay=1
    echo "$(basename "$d") disksize $(cat "$d/disksize") comp_algorithm $(cat "$d/comp_algorithm" 2>/dev/null) mm_stat $(cat "$d/mm_stat" 2>/dev/null)"
  done
  [ "$hay" = 1 ] || echo "(no hay dispositivos zram)"
  echo "### swappiness"; cat /proc/sys/vm/swappiness
  echo "### free"; free -m
  echo "### fstab"; grep -n -i swap /etc/fstab 2>/dev/null || echo "(nada de swap en /etc/fstab)"
  echo "### servicio"
  if command -v systemctl > /dev/null; then
    echo "$SERVICIO enabled $(systemctl is-enabled "$SERVICIO" 2>&1 | head -1) active $(systemctl is-active "$SERVICIO" 2>&1 | head -1)"
  else
    echo "(sin systemctl)"
  fi
  echo "### archivo"; if [ -e "$ARCHIVO" ]; then ls -l "$ARCHIVO"; else echo "(no existe $ARCHIVO)"; fi
  echo "### fin"
}

case "$ORDEN" in
  ver)
    mkdir -p "$AQUI/capturas"
    ver | tee "$AQUI/capturas/swap-ver.txt"
    ;;
  archivo)
    if grep -q "^$ARCHIVO " /proc/swaps; then echo "✓ $ARCHIVO ya está prendido"; exit 0; fi
    LIBRE_MB="$(df -m --output=avail "$(dirname "$ARCHIVO")" 2>/dev/null | tail -1 | tr -d ' ')"
    if [ -n "$LIBRE_MB" ] && [ "$LIBRE_MB" -lt $((MB + 1024)) ]; then
      echo "✗ en $(dirname "$ARCHIVO") quedan $LIBRE_MB MB y el archivo pide $MB (y 1 GB de holgura): no lo hago"; exit 1
    fi
    echo "== un archivo de swap de $MB MB en la microSD: $ARCHIVO (no va a /etc/fstab: al reiniciar ya no está prendido)"
    raiz fallocate -l "${MB}M" "$ARCHIVO" || raiz dd if=/dev/zero of="$ARCHIVO" bs=1M count="$MB" status=none
    raiz chmod 600 "$ARCHIVO"
    raiz mkswap "$ARCHIVO"
    raiz swapon -p 0 "$ARCHIVO"     # prioridad 0: más baja que la de zram; si los dos están prendidos, se llena zram primero
    [ "$SIMULAR" = 1 ] || cat /proc/swaps
    ;;
  quitar-archivo)
    if [ "$SIMULAR" = 0 ] && grep -q "^$ARCHIVO " /proc/swaps; then
      echo "== swapoff $ARCHIVO (si tiene páginas, las regresa a la RAM: puede tardar)"
    fi
    if [ "$SIMULAR" = 1 ] || grep -q "^$ARCHIVO " /proc/swaps; then raiz swapoff "$ARCHIVO"; fi
    raiz rm -f "$ARCHIVO"
    echo "✓ sin $ARCHIVO"
    ;;
  zram-off)
    raiz systemctl stop "$SERVICIO"
    if [ "$SIMULAR" = 0 ]; then
      for z in $(awk '/\/dev\/zram/ {print $1}' /proc/swaps); do raiz swapoff "$z"; done   # por si el servicio no los apagó
      cat /proc/swaps
    fi
    echo "✓ zram apagado hasta zram-on o el siguiente arranque"
    ;;
  zram-on)
    raiz systemctl start "$SERVICIO"
    [ "$SIMULAR" = 1 ] || cat /proc/swaps
    echo "✓ zram como de fábrica"
    ;;
  *)
    echo "uso: bash swap.sh <ver|archivo|quitar-archivo|zram-off|zram-on> [--simular]"; exit 2 ;;
esac
