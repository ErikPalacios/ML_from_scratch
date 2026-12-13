#!/usr/bin/env bash
# Llena un disco chico a propósito y mira qué hace el buffer. NO toca el buffer de verdad ni la microSD entera: arma un disco de
# DISCO_PRUEBA_MB (64 MB: un archivo con ext4, montado en /mnt/dojo-lleno) y corre ahí una banda de prueba con la fuente
# sintética lo más rápido posible (sin GPU: la banda de verdad sigue corriendo) y SIN enviador; cuando ya no cabe, arranca un
# enviador de prueba hacia tu receptor y mira si el buffer vuelve a aceptar. Deja capturas/disco-lleno.txt. ≈ 3–5 min. En la Jetson:
#   sudo -v && bash ~/dojo/offline/disco-lleno.sh
# En la prueba los topes cambian (caso-lleno.env, montado encima del caso.env de la imagen): reserva de fotos 8 MB, BUFFER_MAX_MB
# más grande que el disco (para que se llene el disco y no el tope), todas las dudas con foto. Los eventos de la prueba llegan a tu Mac como la banda «lleno» (no se mezclan con b1).
# DOJO_LLENO_TMPFS=1 usa un volumen tmpfs de Docker en vez del archivo montado (en la Mac: no hay sudo mount).
set -uo pipefail
source "$(dirname "$0")/comun.sh"
MB="${DOJO_LLENO_MB:-$(val DISCO_PRUEBA_MB)}"; B=dojo-lleno-banda; E=dojo-lleno-enviador; MNT=/mnt/dojo-lleno; IMGF="$AQUI/lleno.img"
LLENAR_MAX_S="${DOJO_LLENAR_MAX_S:-600}"; VACIAR_S="${DOJO_VACIAR_S:-90}"
[ -n "$IMG" ] && docker image inspect "$IMG" > /dev/null 2>&1 || { echo "✗ no está la imagen «$IMG»"; exit 1; }
limpiar() {
  docker rm -f "$B" "$E" > /dev/null 2>&1
  if [ "${DOJO_LLENO_TMPFS:-}" = 1 ]; then docker volume rm dojo-lleno > /dev/null 2>&1
  else sudo umount "$MNT" 2> /dev/null; rm -f "$IMGF"; fi
}
trap limpiar EXIT
limpiar
if [ "${DOJO_LLENO_TMPFS:-}" = 1 ]; then
  docker volume create --driver local --opt type=tmpfs --opt device=tmpfs --opt "o=size=${MB}m" dojo-lleno > /dev/null
  MONTA=(-v dojo-lleno:/datos); DISCO="volumen tmpfs dojo-lleno de ${MB} MB"
else
  sudo -n true 2> /dev/null || { echo "✗ primero: sudo -v (montar el disco de prueba pide sudo)"; exit 1; }
  dd if=/dev/zero of="$IMGF" bs=1M count="$MB" status=none && mkfs.ext4 -q -F -m 0 "$IMGF" \
    && sudo mkdir -p "$MNT" && sudo mount -o loop "$IMGF" "$MNT" && sudo chown "$(id -u):$(id -g)" "$MNT" || { echo "✗ no pude armar el disco de prueba"; exit 1; }
  MONTA=(-v "$MNT:/datos"); DISCO="$IMGF (ext4, ${MB} MB) montado en $MNT"
fi
# Los topes de la prueba: el caso.env de siempre con cinco números cambiados.
sed -e 's/^DISCO_RESERVA_MB=.*/DISCO_RESERVA_MB=8/' -e 's/^BUFFER_MAX_MB=.*/BUFFER_MAX_MB=100000/' -e 's/^UMBRAL_DUDA=.*/UMBRAL_DUDA=1.01/' \
    -e 's/^FOTO_CADA=.*/FOTO_CADA=1/' -e 's/^FOTO_MAX_HORA=.*/FOTO_MAX_HORA=1000000/' -e 's/^RESUMEN_CADA_S=.*/RESUMEN_CADA_S=5/' \
    "$AQUI/caso.env" > "$AQUI/caso-lleno.env"
CASO=(-v "$AQUI/caso-lleno.env:/opt/dojo/offline/caso.env:ro")
linea() { docker run --rm "${MONTA[@]}" "${CASO[@]}" "$IMG" linea 2>&1 | sed "s/,/,$1,/"; }
# Los eventos perdidos hasta ahora: el mayor «N en total» (del «! evento perdido», que sale el primero, uno de cada 100 y uno
# por minuto) o «perdidos_disco=N» (del resumen, cada RESUMEN_CADA_S).
perdidos() { docker logs "$B" 2>&1 | sed -nE 's/.*\(seq [0-9]+ queda como hueco; ([0-9]+) en total\).*/\1/p; s/.*perdidos_disco=([0-9]+).*/\1/p' | sort -n | tail -1 | grep . || echo 0; }
SAL="$(salida disco-lleno)"
{
  cabecera disco-lleno disco-lleno.sh
  echo "### config"
  echo "disco $DISCO"
  echo "caso $(grep -E '^(DISCO_RESERVA_MB|BUFFER_MAX_MB|RESERVA_ARCHIVO_MB|PURGA_LOTE|UMBRAL_DUDA|FOTO_CADA|FOTO_MAX_HORA)=' "$AQUI/caso-lleno.env" | tr '\n' ' ')"
  echo "receptor $URL"
  echo "### linea"
  echo "t,fase,red,guardados,pendientes,enviados,ultimo_ok,ultimo_error"
  docker run -d --name "$B" "${MONTA[@]}" "${CASO[@]}" --log-driver json-file "$IMG" banda --fuente sintetica --rapido --banda lleno > /dev/null
  T0=$(ahora); PERDIO=""
  while [ "$(python3 -c "print(int($(ahora) - $T0 < $LLENAR_MAX_S))")" = 1 ]; do
    sleep 5; linea llenando
    # (sin «grep -q»: con pipefail, grep -q cierra el tubo antes y docker logs sale con SIGPIPE: el if daría falso)
    if [ -z "$PERDIO" ] && [ "$(perdidos)" != 0 ]; then PERDIO=$(ahora); fi
    [ -n "$PERDIO" ] && [ "$(python3 -c "print(int($(ahora) - $PERDIO > 15))")" = 1 ] && break
  done
  echo "# lleno $(fecha) · arranca el enviador de prueba"
  T_LLENO=$(ahora)
  docker run -d --name "$E" "${MONTA[@]}" "${CASO[@]}" --network "${DOJO_RED_ENVIADOR:-host}" --mount "type=bind,src=$TOKEN,dst=/run/secretos/token,readonly" \
    -e "DOJO_RECEPTOR=$URL" "$IMG" enviador --banda lleno > /dev/null
  P0="$(perdidos)"
  while [ "$(python3 -c "print(int($(ahora) - $T_LLENO < $VACIAR_S))")" = 1 ]; do sleep 5; linea vaciando; done
  P1="$(perdidos)"
  echo "### tiempos"
  echo "llenar_s $(resta "$T_LLENO" "$T0")"
  echo "primer_perdido_s ${PERDIO:+$(resta "$PERDIO" "$T0")}"
  echo "perdidos_al_llenarse $P0"
  echo "perdidos_con_enviador $((P1 - P0))"
  echo "estado_banda $(docker inspect -f '{{.State.Status}} exit={{.State.ExitCode}}' "$B")"
  echo "tracebacks $(docker logs "$B" 2>&1 | grep -c Traceback)"
  echo "### despues"
  # Antes de parar los contenedores: con DOJO_LLENO_TMPFS el volumen es memoria y se vacía cuando ningún contenedor lo usa.
  docker exec "$E" python3 /opt/dojo/offline/servicio.py revisar 2>&1
  docker stop -t 10 "$B" > /dev/null 2>&1; docker stop -t 10 "$E" > /dev/null 2>&1
  echo "### logs_banda"
  # La cabecera y la PRIMERA línea de cada tipo de aviso (con el disco lleno, pausar fotos y hacer lugar se repiten en ciclo).
  docker logs "$B" 2>&1 | grep -vE "^(resumen|final) " | awk '!/^! / || !visto[substr($0, 1, 22)]++' | head -40
  echo "--- (los avisos «!» por tipo: cuántas veces)"
  docker logs "$B" 2>&1 | grep "^! " | cut -c1-22 | sort | uniq -c | sort -rn
  echo "--- (los resúmenes, cada 5 s:)"
  docker logs "$B" 2>&1 | grep -E "^(resumen|final)" | tail -8
  echo "### logs_enviador"
  docker logs "$E" 2>&1 | tail -12
  echo "### fin"
} > "$SAL" 2>&1
echo "→ $SAL"
grep -E "^(llenar_s|primer_perdido_s|perdidos_al_llenarse|perdidos_con_enviador) " "$SAL"
