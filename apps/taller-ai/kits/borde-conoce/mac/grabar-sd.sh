#!/usr/bin/env bash
# grabar-sd.sh · Dojo TrueML · IA en el borde · estación 1 «Conoce la caja»
#
# Graba la imagen de JetPack en una microSD, desde tu Mac. BORRA TODA LA MICROSD. Corre en tu Mac:
#
#   bash mac/grabar-sd.sh ~/Downloads/jetson-nano-jp461-sd-card-image.zip            # solo revisa y te dice qué disco
#   bash mac/grabar-sd.sh ~/Downloads/jetson-nano-jp461-sd-card-image.zip disk4      # graba en /dev/disk4
#
# Antes de tocar nada:
#   1. Revisa el zip: «unzip -t» comprueba el CRC-32 de lo que trae adentro (si la descarga se cortó, falla), su tamaño
#      se compara con BYTES_IMAGEN de caso.env (el que sirve NVIDIA) y su huella sha256 con SHA256_IMAGEN (NVIDIA no
#      publica una: si está vacía, la imprime para que la anotes y compares la próxima descarga).
#      Y que adentro venga UNA imagen .img (la de JetPack 4.6.1 se llama sd-blob-b01.img y mide 13,816,037,376 bytes).
#   2. Revisa el disco: externo o removible (un lector USB o la ranura SD de tu Mac), físico (no un contenedor APFS ni
#      una imagen de disco), de 128 GB o menos pero con espacio para la imagen, y nunca el disco del que arranca tu Mac.
#   3. Te pide escribir el nombre del disco otra vez.
# Graba con «unzip -p | dd» hacia /dev/rdiskN (el disco «crudo», sin el caché de macOS: varias veces más rápido) sin
# descomprimir la imagen en tu disco. Tarda de 10 a 30 min según la microSD y el lector. Al final la expulsa.
set -euo pipefail

ZIP="${1:-}"
DISCO="${2:-}"
KIT="$(cd "$(dirname "$0")/.." && pwd)"
MAX_GB=128

[ "$(uname -s)" = "Darwin" ] || { echo "Este script es para macOS (diskutil). En Linux usa balenaEtcher."; exit 1; }
[ -f "$ZIP" ] || { echo "Uso: bash $0 <imagen .zip> [diskN]   (no encuentro «$ZIP»)"; exit 1; }

echo "== 1. La imagen: $(basename "$ZIP"), $(($(stat -f %z "$ZIP") / 1000000)) MB"
unzip -l "$ZIP" | tail -n +4 | sed '$d' | sed '$d'
echo "revisando el CRC de cada archivo (unzip -t, ≈ 1 a 3 min)…"
unzip -tq "$ZIP"
TAM="$(stat -f %z "$ZIP")"
TAM_ESPERADO="$(grep -E '^BYTES_IMAGEN=' "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' ')"
if [ "$(basename "$ZIP")" = "$(grep -E '^IMAGEN=' "$KIT/caso.env" | cut -d= -f2 | tr -d ' ')" ] && [ -n "$TAM_ESPERADO" ]; then
  [ "$TAM" = "$TAM_ESPERADO" ] || { echo "✗ pesa $TAM bytes y la de NVIDIA pesa $TAM_ESPERADO (BYTES_IMAGEN): no grabo."; exit 1; }
  echo "✓ $TAM bytes, los mismos que sirve NVIDIA"
fi
# Lo que dd va a escribir: la única imagen .img del zip, y cuánto mide descomprimida.
IMGS="$(unzip -Z1 "$ZIP" | grep -E '\.img$' || true)"
[ -n "$IMGS" ] && [ "$(printf '%s\n' "$IMGS" | wc -l | tr -d ' ')" = 1 ] || { echo "✗ el zip no trae exactamente una imagen .img (trae: ${IMGS:-ninguna}): no grabo."; exit 1; }
IMG="$IMGS"
TAM_IMG="$(unzip -l "$ZIP" "$IMG" | awk 'NR == 4 {print $1}')"
echo "adentro: $IMG, $TAM_IMG bytes descomprimida (lo que dd escribe en la microSD)"
HUELLA="$(shasum -a 256 "$ZIP" | cut -d' ' -f1)"
ESPERADA="$(grep -E '^SHA256_IMAGEN=' "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' ')"
echo "sha256 $HUELLA"
if [ -z "$ESPERADA" ]; then
  echo "caso.env no trae SHA256_IMAGEN: anota esta huella (pégala en SHA256_IMAGEN) para comparar la próxima descarga."
elif [ "$HUELLA" = "$ESPERADA" ]; then
  echo "✓ igual a SHA256_IMAGEN de caso.env"
else
  echo "✗ no es la de caso.env ($ESPERADA). O la imagen es otra, o la descarga está mal: no grabo."; exit 1
fi

echo "== 2. Los discos externos que ve tu Mac"
diskutil list external physical
# La ranura SD de algunas Mac sale como «internal, physical»: si alguno de esos es removible, también se lista.
for d in $(diskutil list physical | sed -n 's|^/dev/\(disk[0-9]*\) (internal, physical).*|\1|p'); do
  diskutil info "$d" | grep -Eq 'Removable Media: +Removable' && diskutil list "$d"
done
if [ -z "$DISCO" ]; then
  echo "Mete la microSD, busca arriba su «/dev/diskN» (el tamaño te dice cuál es) y vuelve a correr con ese diskN al final."
  exit 0
fi
[[ "$DISCO" =~ ^disk[0-9]+$ ]] || { echo "El disco va como «disk4», sin /dev/ ni «s1»"; exit 1; }
INFO="$(diskutil info "$DISCO")" || { echo "No existe $DISCO"; exit 1; }
echo "$INFO" | grep -E 'Device Node|Media Name|Disk Size|Device Location|Removable Media|Protocol|Virtual'
ARRANQUE="$(diskutil info / | sed -n 's/.*Part of Whole: *//p')"
ALMACEN="$(diskutil info / | sed -n 's/.*APFS Physical Store: *\(disk[0-9]*\).*/\1/p')"
[ "$DISCO" != "disk0" ] && [ "$DISCO" != "$ARRANQUE" ] || { echo "✗ $DISCO es el disco de tu Mac: no grabo ahí."; exit 1; }
[ -z "$ALMACEN" ] || [ "$DISCO" != "$ALMACEN" ] || { echo "✗ $DISCO guarda el sistema de tu Mac (APFS Physical Store): no grabo ahí."; exit 1; }
# Un contenedor APFS o una imagen montada dicen «Virtual: Yes»: no son una tarjeta, son una vista de otro disco.
echo "$INFO" | grep -Eq 'Virtual: +Yes' && { echo "✗ $DISCO es un disco virtual (un contenedor APFS o una imagen de disco), no una microSD: no grabo ahí."; exit 1; }
# Un lector USB dice «Device Location: External»; la ranura SD de una MacBook dice «Internal», pero «Removable».
echo "$INFO" | grep -Eq 'Device Location: +External|Removable Media: +Removable' || { echo "✗ $DISCO no es externo ni removible: no grabo ahí."; exit 1; }
BYTES="$(echo "$INFO" | sed -n 's/.*Disk Size:.*(\([0-9]*\) Bytes).*/\1/p')"
[ -n "$BYTES" ] && [ "$BYTES" -le $((MAX_GB * 1000000000)) ] || { echo "✗ $DISCO mide más de $MAX_GB GB: no parece una microSD."; exit 1; }
[ "$BYTES" -ge "$TAM_IMG" ] || { echo "✗ $DISCO mide $BYTES bytes y la imagen $TAM_IMG: no cabe (¿el lector está vacío?)."; exit 1; }
NOMBRE="$(echo "$INFO" | sed -n 's/.*Media Name: *//p' | head -1)"

echo "== 3. Confirma"
echo "Esto BORRA TODO lo que hay en /dev/$DISCO («$NOMBRE», $((BYTES / 1000000000)) GB)."
read -r -p "Escribe «$DISCO» para grabar: " R
[ "$R" = "$DISCO" ] || { echo "No grabé nada."; exit 1; }

echo "== 4. Grabando (pide tu contraseña de la Mac para sudo; Ctrl+T muestra el avance)"
sudo -v
diskutil unmountDisk "/dev/$DISCO"
INICIO=$(date +%s)
unzip -p "$ZIP" "$IMG" | sudo dd of="/dev/r$DISCO" bs=1m
sync
echo "grabada en $(( $(date +%s) - INICIO )) s"
diskutil eject "/dev/$DISCO" || true
echo "✓ Listo. Si macOS dice «el disco no se puede leer»: Ignorar. Es Linux (ext4), tu Mac no lo entiende."
