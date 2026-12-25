"""Paso 3: cambiar de índice sin reiniciar la API. Tu Vivo mira a dónde apunta el alias; si se movió, abre el índice nuevo
mientras el de siempre sigue contestando, lo estrena con una pregunta y, ya caliente, cambia una referencia. Cada petición
toma su índice una vez, al llegar, y termina con él.

Contrato:
- Vivo(alias, abrir=None): abrir(nombre) → un Recuperador (por omisión recuperar.abrir(nombre=nombre)). No abre nada todavía.
- .tomar() → el Recuperador que contesta ahora, o None si todavía no hay. No espera a nadie: es leer una referencia.
- .revisar() → "igual", "cambio" o "error". Una vuelta:
  1. Lee el alias. Si apunta al que ya sirve, borra el error que hubiera y devuelve "igual".
  2. Si apunta al anterior, que sigue abierto, lo intercambia sin abrir nada: "cambio" (así regresar tarda milisegundos).
     Solo si su manifiesto no ha cambiado desde que lo abrió: si alguien rehízo ese índice, se abre otra vez (3).
  3. Si apunta a otro, lo abre, lo calienta (.recuperar con config vivo.calentar, persona=None) y después cambia las
     referencias: el nuevo sirve y el que servía queda como anterior, abierto. "cambio".
  4. Si no se puede abrir o calentar, NO suelta el que sirve: guarda el error ("ValueError: …") y devuelve "error". El
     mismo intento no se repite en cada vuelta: solo si cambia el alias, el manifiesto de ese índice o
     config servicio.modelo_consulta.
- .estado() → {"alias", "alias_dice" (a dónde apunta), "sirviendo", "anterior", "error", "cambios": [{"de", "a", "ms",
  "abierto" (True si ya estaba abierto), "cuando": reloj()}]}. ms = lo que tardó en quedar sirviendo, desde que lo vio.
- .seguir(cada_s): un hilo daemon que corre revisar() cada cada_s segundos y que ninguna excepción mata.
"""

from __future__ import annotations
import sys
import threading
import time
from pathlib import Path
from _comun import INDICES, config, reloj
from alias import resolver


class Vivo:

    def __init__(self, alias: str, abrir=None):
        raise NotImplementedError("paso 3: Vivo.__init__")

    def tomar(self):
        raise NotImplementedError("paso 3: Vivo.tomar")

    def revisar(self) -> str:
        raise NotImplementedError("paso 3: Vivo.revisar")

    def estado(self) -> dict:
        raise NotImplementedError("paso 3: Vivo.estado")

    def seguir(self, cada_s: float) -> None:
        raise NotImplementedError("paso 3: Vivo.seguir")
