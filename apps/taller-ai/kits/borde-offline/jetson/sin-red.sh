#!/usr/bin/env bash
# Desconecta la red de la Jetson SIN_RED_S segundos (5 min) con la banda corriendo, la reconecta y mide cómo se vacía el atraso.
# Deja capturas/sin-red.txt. ≈ 5 min + lo que tarde en vaciarse. En la Jetson:
#   sudo -v && bash ~/dojo/offline/sin-red.sh            # 300 s (SIN_RED_S de caso.env)
#   sudo -v && bash ~/dojo/offline/sin-red.sh 60         # otro tiempo
# Desde la Mac va con «ssh -t» (sudo -v te pide la contraseña y necesita una terminal):
#   ssh -t jetson-dojo 'sudo -v && bash ~/dojo/offline/sin-red.sh'
# Tu SSH pasa por la misma red: el script se suelta solo (nohup + setsid) y sigue aunque tu terminal se congele. Vuelve a
# entrar ≈ 1 min después de que termine el corte y mira: tail -f ~/dojo/offline/capturas/sin-red.log
# Cómo corta: con NetworkManager (el de JetPack), «nmcli networking off/on»; si no está, «ip link set <interfaz> down/up» de la
# interfaz por la que se llega a la Mac. Lo hace un «interruptor» que corre como root: el script suelto ya no tiene tu terminal,
# y sin terminal sudo no le acepta tu sudo -v (en Ubuntu 18.04, sudo 1.8.21, el permiso se guarda por terminal: un proceso
# suelto pide la contraseña otra vez y no tiene dónde). Por eso el interruptor nace antes de soltarse, con «sudo -b» (sudo lo
# deja corriendo aparte y regresa), y el script solo le avisa con dos archivos: capturas/.sin-red-cortar y .sin-red-reconectar.
# Pase lo que pase con el script, el interruptor vuelve a prender la red a lo más SIN_RED_S + 120 s después de cortarla.
# DOJO_CORTAR y DOJO_RECONECTAR cambian el corte (en la Mac: docker network disconnect/connect, sin interruptor ni sudo).
set -uo pipefail
source "$(dirname "$0")/comun.sh"
S="${1:-$(val SIN_RED_S)}"
case "$S" in --aqui) S="$(val SIN_RED_S)";; esac
if [ -z "${DOJO_CORTAR:-}" ]; then
  MAC_IP="$(echo "$URL" | sed -E 's#^https?://([^:/]+).*#\1#')"
  IFZ="$(ip route get "$MAC_IP" 2>/dev/null | sed -n 's/.* dev \([^ ]*\).*/\1/p' | head -1)"
  if command -v nmcli > /dev/null; then RED_OFF="nmcli networking off"; RED_ON="nmcli networking on"
  else RED_OFF="ip link set ${IFZ:-eth0} down"; RED_ON="ip link set ${IFZ:-eth0} up"; fi
  CORTAR="touch $CAPT/.sin-red-cortar"; RECONECTAR="touch $CAPT/.sin-red-reconectar"   # los avisos al interruptor
  TXT_CORTAR="sudo $RED_OFF"; TXT_RECONECTAR="sudo $RED_ON"
  # Suelto de la terminal (si no lo está ya): cortar la red congela el SSH.
  if [ "${DOJO_SUELTO:-}" != 1 ]; then
    sudo -n true 2> /dev/null || { echo "✗ primero: sudo -v, desde una terminal (ssh -t jetson-dojo 'sudo -v && bash ~/dojo/offline/sin-red.sh'): el corte y la reconexión piden sudo, y el script suelto ya no podrá preguntarte"; exit 1; }
    rm -f "$CAPT/.sin-red-cortar" "$CAPT/.sin-red-reconectar"
    # El interruptor (root, suelto): espera el aviso de cortar (≤ 180 s), corta, espera el de reconectar (≤ S + 120 s) y reconecta.
    sudo -n -b setsid nohup sh -c '
      C="$1/.sin-red-cortar"; R="$1/.sin-red-reconectar"; S="$2"; OFF="$3"; ON="$4"
      fin=$(( $(date +%s) + 180 ))
      while [ ! -f "$C" ]; do [ "$(date +%s)" -gt "$fin" ] && { echo "sin aviso de cortar en 180 s: no corto"; exit 0; }; sleep 1; done
      $OFF; echo "red cortada $(date +%H:%M:%S) ($OFF: código $?)"
      tope=$(( $(date +%s) + S + 120 ))
      while [ ! -f "$R" ] && [ "$(date +%s)" -lt "$tope" ]; do sleep 1; done
      $ON; echo "red de vuelta $(date +%H:%M:%S) ($ON: código $?)"
      rm -f "$C" "$R"' interruptor "$CAPT" "$S" "$RED_OFF" "$RED_ON" > "$CAPT/sin-red-interruptor.log" 2>&1 < /dev/null \
      || { echo "✗ no pude dejar el interruptor de la red (sudo -n -b)"; exit 1; }
    DOJO_SUELTO=1 setsid nohup bash "$0" "$S" > "$CAPT/sin-red.log" 2>&1 < /dev/null &
    sleep 1   # que alcance a soltarse (setsid + nohup) antes de que se cierre tu SSH: si no, el cierre puede llevárselo
    echo "✓ corre suelto (pid $!): corta la red en 30 s por $S s. Tu SSH se va a congelar; vuelve a entrar en ≈ $(( (S + 90) / 60 + 1 )) min."
    echo "  tail -f ~/dojo/offline/capturas/sin-red.log · la captura: capturas/sin-red*.txt"
    exit 0
  fi
else
  CORTAR="$DOJO_CORTAR"; RECONECTAR="${DOJO_RECONECTAR:?con DOJO_CORTAR también DOJO_RECONECTAR}"
  TXT_CORTAR="$CORTAR"; TXT_RECONECTAR="$RECONECTAR"
fi
VACIAR="$(val VACIAR_MAX_S)"; SAL="$(salida sin-red)"
muestra() { echo "$(svc linea)" | sed "s/,/,$1,/"; }
# Lo que se escribe a la microSD mientras tanto: /sys/block/<disco>/stat, campo 7 = sectores de 512 B escritos desde el boot.
# El disco es el de /var/lib/docker (donde vive el volumen dojo-datos). Cuenta TODO lo que se escribió ahí (logs, journal…).
DISCO="$(basename "$(findmnt -no SOURCE -T /var/lib/docker 2> /dev/null)" 2> /dev/null | sed -E 's/p?[0-9]+$//')"
sectores() { [ -n "$DISCO" ] && [ -r "/sys/block/$DISCO/stat" ] && awk '{print $7}' "/sys/block/$DISCO/stat"; }
guardados() { svc linea | cut -d, -f3; }
{
  cabecera sin-red sin-red.sh
  echo "### config"
  echo "sin_red_s $S"
  echo "receptor $URL"
  echo "cortar $TXT_CORTAR"
  echo "reconectar $TXT_RECONECTAR"
  echo "vaciar_max_s $VACIAR"
  echo "### antes"
  svc revisar
  S0="$(sectores)"; G0="$(guardados)"; T0=$(ahora)
  echo "### linea"
  echo "t,fase,red,guardados,pendientes,enviados,ultimo_ok,ultimo_error"
  # El atraso «normal» (la banda genera mientras el enviador espera ENVIO_CADA_S): vacío = volver a eso.
  NORMAL=0
  for i in 1 2 3 4 5 6; do L="$(muestra antes)"; echo "$L"; P="$(echo "$L" | cut -d, -f5)"; [ "${P:-0}" -gt "$NORMAL" ] 2>/dev/null && NORMAL="$P"; sleep 5; done
  T_CORTE=$(ahora); echo "# corte $(fecha)"
  $CORTAR > /dev/null 2>&1 || echo "# ✗ no pude cortar: $CORTAR"
  while [ "$(python3 -c "print(int($(ahora) - $T_CORTE < $S))")" = 1 ]; do muestra sin_red; sleep 10; done
  T_VUELTA=$(ahora); echo "# reconexion $(fecha)"
  $RECONECTAR > /dev/null 2>&1 || echo "# ✗ no pude reconectar: $RECONECTAR"
  T_VACIO=""
  while [ "$(python3 -c "print(int($(ahora) - $T_VUELTA < 3 * $VACIAR))")" = 1 ]; do
    L="$(muestra vaciando)"; echo "$L"
    P="$(echo "$L" | cut -d, -f5)"
    if [ -n "$P" ] && [ "$P" -le "$NORMAL" ] 2> /dev/null; then T_VACIO=$(ahora); break; fi
    sleep 2
  done
  for i in 1 2 3; do sleep 5; muestra despues; done
  echo "### tiempos"
  echo "corte_s $(resta "$T_VUELTA" "$T_CORTE")"
  echo "vaciar_s ${T_VACIO:+$(resta "$T_VACIO" "$T_VUELTA")}"
  echo "atraso_normal $NORMAL"
  S1="$(sectores)"; G1="$(guardados)"; T1=$(ahora)
  echo "### escrituras"
  if [ -n "$S0" ] && [ -n "$S1" ]; then
    python3 -c "
s, g, t, dia = ($S1 - $S0) * 512, max(1, ${G1:-0} - ${G0:-0}), $T1 - $T0, $(val HORAS_DIA) * 3600 / $(val SEG_PRODUCTO)
print('disco $DISCO')
print('segundos {:.0f}'.format(t))
print('bytes_escritos {}'.format(s))
print('eventos_guardados {}'.format(g))
print('bytes_por_evento {:.0f}'.format(s / g))
print('mb_dia {:.0f} (a {:.0f} eventos/día; incluye todo lo que se escribió en ese disco)'.format(s / g * dia / 1e6, dia))"
  else
    echo "disco sin_dato (no encontré /sys/block/<disco>/stat del disco de /var/lib/docker${DISCO:+: $DISCO})"
  fi
  echo "### despues"
  svc revisar
  echo "### receptor"
  svc resumen
  echo "### logs_enviador"
  docker logs --since "$(python3 -c "print(int($(ahora) - $T_CORTE + 35))")s" "$CE" 2>&1 | tail -30
  echo "### fin"
} > "$SAL" 2>&1
echo "→ $SAL"
grep -E "^(corte_s|vaciar_s) " "$SAL"
