#!/usr/bin/env bash
# La ventana: el engine de la ranura nueva se construye y se verifica ANTES de cambiar nada, con la banda parada, SIN docker stop.
#   bash ~/dojo/ota/construir.sh b        # ≈ 7–8 min con la banda parada (s_primer_arranque de la estación 5, MUESTRA)
# 1. intenta construir con la banda corriendo: la guarda de memoria de la estación 2 dice que no cabe (código 6). Se guarda.
# 2. sube en caliente el tope de memoria de la banda a MEMORIA_VENTANA_MB (docker update; construir pide 2,324 MiB).
# 3. pide la ventana: ranuras.py construir b --ventana escribe fase=construir en estado.json.
# 4. espera: el supervisor de la banda lo nota, sale (9), Docker lo levanta y, ANTES de arrancar la pipeline, construye y
#    verifica; vuelve a fase normal y arranca la banda con el modelo de siempre. Si se va la luz a la mitad, al volver la
#    banda arranca, ve fase=construir y sigue sola (con docker stop + unless-stopped, después de un corte la banda NO volvería).
# 5. regresa el tope a MEMORIA_BANDA_MB y deja capturas/construir-<ranura>.txt con los segundos que la banda estuvo parada.
set -uo pipefail
source "$(dirname "$0")/comun.sh"
X="${1:?uso: bash construir.sh a|b}"
case "$X" in a|b) ;; *) echo "uso: bash construir.sh a|b"; exit 2 ;; esac
MAXS="${DOJO_VENTANA_MAX_S:-1800}"
SAL="$(salida "construir-$X")"
tope() {
  echo "docker update --memory ${1}m --memory-swap $(($1 * 2))m $CB"
  docker update --memory "${1}m" --memory-swap "$(($1 * 2))m" "$CB" > /dev/null 2>&1 && echo "tope ${1} MB" || echo "✗ docker update falló"
}
{
  cabecera "construir-$X" construir.sh
  echo "### en_caliente"
  ota construir "$X" 2>&1; RC=$?
  echo "codigo $RC"
  if [ "$RC" = 6 ]; then
    echo "### tope_ventana"
    tope "$(val MEMORIA_VENTANA_MB)"
    echo "### pedir"
    ota construir "$X" --ventana 2>&1; RC=$?
    echo "codigo $RC"
    if [ "$RC" = 0 ]; then
      echo "### espera"
      echo "t,fase,banda,salud"
      T0=$(ahora); ANT=""
      while :; do
        E="$(estado_json)"; F="$(echo "$E" | clave fase)"
        B="$(docker inspect -f '{{.State.Status}},{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$CB" 2>&1)"
        L="$F,$B"; [ "$L" != "$ANT" ] && echo "$(resta "$(ahora)" "$T0"),$L" && ANT="$L"
        if [ "$F" != construir ] && [ -n "$F" ]; then break; fi
        [ "$(python3 -c "print(int($(ahora) - $T0 > $MAXS))")" = 1 ] && { echo "$(resta "$(ahora)" "$T0"),$L,se acabó la espera ($MAXS s)"; break; }
        sleep "${DOJO_ESPERA_PASO_S:-5}"
      done
      echo "### ventana"
      echo "$E" | python3 -c 'import json,sys; d=json.loads(sys.stdin.read() or "{}"); v=d.get("ultima_ventana") or {}
for k in sorted(v): print("{} {}".format(k, v[k]))'
      echo "### logs_banda"
      docker logs --tail 40 "$CB" 2>&1 | grep -E "^(### |ranura|engine|s_construir|estado|resultado|s_parada|s_ventana|cabe|memavailable|dmax|top1|codigo|motivo|activa|sana)" | tail -30 | sed 's/^/  /' 
    fi
    echo "### tope_normal"
    tope "$(val MEMORIA_BANDA_MB)"
  fi
  ota estado 2>&1 | sed -n '/^### estado/,$p'
  echo "### fin"
} > "$SAL" 2>&1
sed -n '/^### espera/,/^### logs_banda/p' "$SAL" | grep -v "^### logs_banda"
grep -E "^(codigo|resultado|s_parada|s_construir) " "$SAL" | tr '\n' ' '; echo
echo "→ $SAL"
grep -q "^resultado lista" "$SAL" || grep -q "^### construir" "$SAL"
