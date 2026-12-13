#!/usr/bin/env bash
# Mira la vigilancia después de promover, hasta que termina (la confirma o la regresa el supervisor, solo). En la Jetson.
#   bash ~/dojo/ota/vigilar.sh            # cada 30 s, hasta 30 min (VIGILANCIA_MIN_PRODUCTOS a un producto cada 1.5 s ≈ 10 min)
# No decide nada: lee estado.json y lo que la banda publica en /dev/shm. Deja capturas/vigilancia.txt.
set -uo pipefail
source "$(dirname "$0")/comun.sh"
PASO="${DOJO_VIGILAR_PASO_S:-30}"; MAX="${DOJO_VIGILAR_MAX_S:-1800}"
SAL="$(salida vigilancia)"
{
  cabecera vigilancia vigilar.sh
  echo "### espera"
  echo "t,fase,activa,intentos,productos,dudoso,fps,salud"
  T0=$(ahora)
  while :; do
    E="$(estado_json)"
    V="$(docker exec "$CB" cat /dev/shm/dojo-banda.json 2>/dev/null || echo '{}')"
    O="$(docker exec "$CB" cat /dev/shm/dojo-ota.json 2>/dev/null || echo '{}')"
    F="$(echo "$E" | clave fase)"
    echo "$(resta "$(ahora)" "$T0"),$F,$(echo "$E" | clave activa),$(echo "$E" | clave intentos),$(echo "$V" | clave productos),$(echo "$V" | clave dudoso),$(echo "$O" | clave fps),$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$CB" 2>/dev/null)"
    [ "$F" != vigilancia ] && break
    [ "$(python3 -c "print(int($(ahora) - $T0 > $MAX))")" = 1 ] && { echo "se acabó la espera (sigue en vigilancia)"; break; }
    sleep "$PASO"
  done
  ota historial 2>&1 | sed -n '/^### historial/,$p' | sed -n '1p;$p'   # el encabezado y el último evento (confirmar o regresar)
  ota estado 2>&1 | sed -n '/^### estado/,$p'
  echo "### fin"
} > "$SAL" 2>&1
tail -12 "$SAL"
echo "→ $SAL"
