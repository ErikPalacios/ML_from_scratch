#!/usr/bin/env python3
"""La banda de la estación 7 con el gancho de la estación 8 puesto. Python 3.6. No se toca.

servicio_vigila.py hace que el supervisor de la estación 7 corra ESTE archivo como hijo en lugar de sombra.py, con las mismas
opciones. Aquí:
  1. metricas.instalar_prioridad(buffer): si un EVENTO no cabe, primero se sacrifican métricas (las enviadas y luego 1 de cada 2
     de las viejas sin enviar) y después la estación 6 hace lo suyo. Envuelve buffer.Buffer.hacer_lugar; buffer.py no cambia.
  2. gancho.instalar(banda): envuelve banda.main para que, justo antes de arrancar (cuando sombra.py ya puso su MotorDoble), el
     motor quede envuelto en MotorVigia (o, en la Mac con DOJO_OTA_FALSO=1, Banda.producto con tensores falsos).
  3. sombra.main(): la banda de la estación 7 tal cual (que a su vez es banda.py de la estación 6, con o sin sombra).
Solo para las pruebas de la Mac: si existe <DOJO_VIGIA_RAIZ>/reloj_desfase_s, la hora de los eventos se corre esos segundos (una
Jetson sin NTP ni pila), igual que la del vigía.
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
OTA = os.environ.get("DOJO_OTA_DIR", "/opt/dojo/ota")
OFFLINE = os.environ.get("DOJO_OFFLINE", "/opt/dojo/offline")
CAMARA = os.environ.get("DOJO_CAMARA", "/opt/dojo/camara")
for d in (OFFLINE, OTA, AQUI):
    if d not in sys.path:
        sys.path.insert(0, d)

import buffer as buffer_mod  # noqa: E402  (estación 6)
import banda as banda_mod  # noqa: E402  (estación 6)
import evento as evento_mod  # noqa: E402  (estación 6)
import gancho  # noqa: E402
import metricas  # noqa: E402
import vigia  # noqa: E402


def reloj_de_prueba():
    raiz = os.environ.get("DOJO_VIGIA_RAIZ", "")
    d = vigia.Lector(raiz.rstrip("/")).desfase_prueba() if raiz else 0.0
    if d:
        evento_mod.hora_iso = lambda: vigia.hora_iso(d)
        print("### reloj\n(prueba) la hora de esta «Jetson» está corrida {:+.0f} s".format(d))


def main():
    metricas.instalar_prioridad(buffer_mod)
    reloj_de_prueba()
    gancho.instalar(banda_mod, CAMARA, falso=os.environ.get("DOJO_OTA_FALSO", "") == "1")
    import sombra                                 # estación 7: importa banda (el mismo módulo, ya con el gancho en main)
    sombra.main()


if __name__ == "__main__":
    main()
