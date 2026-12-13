#!/usr/bin/env bash
# consola-serie.sh · Dojo TrueML · IA en el borde · estación 1 «Conoce la caja»
#
# La primera vez sin monitor: con la Jetson alimentada por el conector de barril (5 V, 4 A, con el jumper J48 puesto) y
# un cable micro-USB de DATOS de la Jetson a tu Mac, la Jetson aparece como un puerto serie USB. Este script lo busca y
# abre la consola con screen, a 115200 baudios. Corre en tu Mac:
#
#   bash mac/consola-serie.sh
#
# Es lo que dice la guía de NVIDIA para macOS (sudo screen /dev/cu.usbmodem… 115200). Para salir de screen: Ctrl+A,
# después K, y «y». Si no sale la pantalla de configuración, presiona la barra espaciadora o Enter (la consola no se
# redibuja sola al conectarte).
set -euo pipefail

PUERTOS=(/dev/cu.usbmodem*)
if [ ! -e "${PUERTOS[0]}" ]; then
  echo "No veo ningún /dev/cu.usbmodem*. Revisa:"
  echo "  - que la Jetson ya arrancó (≈ 1 min después de conectar el barril; el LED verde junto al micro-USB prendido);"
  echo "  - que el cable micro-USB sea de datos (muchos solo cargan) y vaya directo a tu Mac;"
  echo "  - que la imagen sea la de NVIDIA recién grabada: la consola de la primera configuración solo sale ahí."
  exit 1
fi
echo "Puertos: ${PUERTOS[*]}"
echo "Abriendo ${PUERTOS[0]} a 115200 (sudo te pide la contraseña de tu Mac). Salir: Ctrl+A, K, y."
sleep 2
exec sudo screen "${PUERTOS[0]}" 115200
