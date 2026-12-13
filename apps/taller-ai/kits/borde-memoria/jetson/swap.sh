#!/usr/bin/env bash
# El swap de la Jetson: verlo, y cambiarlo de forma reversible para la prueba de presion.py. Corre en la Jetson, en
# ~/dojo/memoria/. Lo que cambia pide sudo (haz «sudo -v» antes, o corre por «ssh -t» para que te pida la contraseña).
#   bash ~/dojo/memoria/swap.sh ver              # swap prendido, zram, swappiness, free -m, /etc/fstab → capturas/swap-ver.txt
#   bash ~/dojo/memoria/swap.sh zram-off         # apaga zram (swapoff y reset de cada /dev/zramN; al reiniciar vuelve solo)
#   bash ~/dojo/memoria/swap.sh archivo          # un archivo de swap de SWAP_ARCHIVO_MB en la microSD (NO va a /etc/fstab); ≈ 2–4 min
#   bash ~/dojo/memoria/swap.sh quitar-archivo   # lo apaga y lo borra
#   bash ~/dojo/memoria/swap.sh zram-on          # zram de vuelta (como de fábrica)
#   bash swap.sh <orden> --simular               # solo dice qué haría, sin sudo y sin tocar nada
#
# Qué es cada cosa:
# - swap: espacio para sacar de la RAM las páginas que nadie usa en ese momento. Cuando un programa las vuelve a tocar, el kernel
#   las trae de regreso (eso tarda: es lo que mide presion.py).
# - zram: un swap que vive EN la RAM, comprimido. JetPack lo prende de fábrica con el servicio nvzramconfig (≈ la mitad de la
#   RAM, un /dev/zramN por núcleo, con prioridad 5 y el compresor lzo: /etc/systemd/nvzramconfig.sh). Mover una página a zram
#   es comprimirla (CPU, microsegundos) y no escribe en la microSD.
# - un archivo de swap en la microSD: más lugar, pero cada página que sale se escribe en la tarjeta (lento, y la desgasta).
# - swappiness (/proc/sys/vm/swappiness): qué tanto prefiere el kernel mandar a swap en lugar de soltar page cache.
# Seguridad (la estación no deja nada escrito en /etc): el archivo de swap NO se escribe en /etc/fstab (se va solo al
# reiniciar) y zram se apaga a mano (swapoff + reset), sin «systemctl disable»: el arranque no cambia. Para volver a como
# estaba: quitar-archivo y zram-on, o reiniciar.
# Ojo: «systemctl stop nvzramconfig» NO apaga zram: el servicio es Type=simple, corre su script al arrancar y no tiene ExecStop.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
CASO="$AQUI/caso.env"; [ -f "$CASO" ] || CASO="$AQUI/../caso.env"
leer() { grep -m1 "^$1=" "$CASO" 2>/dev/null | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
MB="$(leer SWAP_ARCHIVO_MB)"; MB="${MB:-2048}"
ARCHIVO="$(leer SWAP_ARCHIVO)"; ARCHIVO="${ARCHIVO:-/var/dojo-swapfile}"
SERVICIO="$(leer ZRAM_SERVICIO)"; SERVICIO="${SERVICIO:-nvzramconfig}"
PRIO="$(leer ZRAM_PRIORIDAD)"; PRIO="${PRIO:-5}"
ORDEN="${1:-}"; SIMULAR=0
[ "${2:-}" = "--simular" ] && SIMULAR=1
raiz() {   # un comando con permisos de root: con sudo si no eres root; con --simular, solo se dice
  if [ "$SIMULAR" = 1 ]; then echo "+ sudo $*"; return 0; fi
  if [ "$(id -u)" = 0 ]; then "$@"; else sudo -n "$@" || { echo "✗ falló «sudo $*» (si pidió contraseña: «sudo -v» antes, o ssh -t). Para dejar el swap como de fábrica: bash ~/dojo/memoria/swap.sh quitar-archivo; bash ~/dojo/memoria/swap.sh zram-on (o reinicia)"; exit 1; }; fi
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
    # dd y no fallocate: el man de swapon (Ubuntu 18.04) dice que un archivo de fallocate en ext4 puede tener «huecos» (holes)
    # y swapon lo rechaza; con dd cada bloque se escribe de verdad (por eso tarda: ≈ 10–20 MB/s en la microSD).
    raiz dd if=/dev/zero of="$ARCHIVO" bs=1M count="$MB" status=none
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
    # 1) swapoff: regresa a la RAM lo que haya en zram (necesita RAM libre para descomprimirlo); 2) reset: suelta la memoria
    # del dispositivo (la doc de zram del kernel; un dispositivo prendido no se puede resetear).
    if [ "$SIMULAR" = 1 ]; then ZS="/dev/zram0 /dev/zram1 /dev/zram2 /dev/zram3"; else ZS="$(awk '/^\/dev\/zram/ {print $1}' /proc/swaps)"; fi
    [ -n "$ZS" ] || { echo "✓ zram ya estaba apagado"; exit 0; }
    for z in $ZS; do
      raiz swapoff "$z"
      raiz sh -c "echo 1 > /sys/block/$(basename "$z")/reset"
    done
    [ "$SIMULAR" = 1 ] || cat /proc/swaps
    echo "✓ zram apagado hasta zram-on o el siguiente arranque"
    ;;
  zram-on)
    # Después de un reset, disksize vale 0 y el script de fábrica lo vuelve a armar (systemctl start corre nvzramconfig.sh otra
    # vez). Si un dispositivo no se reseteó (disksize > 0), basta con swapon -p 5: rearmarlo daría «Device or resource busy».
    if [ "$SIMULAR" = 1 ]; then
      raiz systemctl start "$SERVICIO"
    else
      HAY=0
      for d in /sys/block/zram*; do
        [ -e "$d/disksize" ] || continue
        if [ "$(cat "$d/disksize")" != 0 ]; then HAY=1; grep -q "^/dev/$(basename "$d") " /proc/swaps || raiz swapon -p "$PRIO" "/dev/$(basename "$d")"; fi
      done
      [ "$HAY" = 1 ] || raiz systemctl start "$SERVICIO"
      sleep 2; cat /proc/swaps
    fi
    echo "✓ zram como de fábrica"
    ;;
  *)
    echo "uso: bash swap.sh <ver|archivo|quitar-archivo|zram-off|zram-on> [--simular]"; exit 2 ;;
esac
