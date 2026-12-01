"""Paso 5: el simulacro de una actualización en el despacho: subir de versión, regresar, y una versión que sale mal.

    python mundo/red.py correr -- python pipeline/simulacro.py

Antes: la v1 instalada (paso 3), y en el USB despacho-v2 y despacho-v3 (la rota). Lo que pasa, en orden, midiendo:
  1. instalar v2 sobre v1     → cuánto tarda y cuántos segundos el gateway no contesta (el corte)
  2. regresar                 → de vuelta en v1, sin internet: cuánto tarda y su corte
  3. instalar v2 otra vez     → queda v2 como actual y v1 como anterior
  4. instalar v3 (la rota)    → tiene que fallar su prueba de humo y regresar SOLA a v2
Mientras, un vigilante le pregunta al gateway cada segundo (/health/liveliness) y anota cuándo no contesta.

Contrato (lo revisa verificar.py regreso):
- Vigilante(): un hilo que, mientras corre, pide GET /health/liveliness al gateway cada SEG segundos (timeout 2 s) y
  guarda (t, ok). .iniciar(), .detener() → {"pedidos", "fallidos", "corte_s"}: corte_s = la racha más larga de
  fallos seguidos, en segundos (fallos × SEG).
- medir(nombre, accion) → corre accion() con un Vigilante y devuelve {"paso", "ok", "detalle", "segundos", "corte_s",
  "actual"}: ok = accion terminó sin excepción; detalle = lo que devolvió o el texto del error; actual = la versión
  actual de estado.json al terminar.
- correr() → escribe resultados/simulacro.json: {"fecha", "pasos": [los 4 medir], "final": {"actual", "anterior"},
  "ok"}. ok = los pasos 1–3 salieron bien, el 4 falló (como debe) y al final actual es v2 y anterior v1.
"""
from __future__ import annotations

import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import instalar as inst  # noqa: E402
from mundo.comun import RESULTADOS, USB, escribir_json, http, url  # noqa: E402

SEG = 1.0


class Vigilante:
    def __init__(self):
        self.marcas: list[tuple[float, bool]] = []
        self._alto = threading.Event()
        self._hilo = threading.Thread(target=self._vigilar, daemon=True)

    def _vigilar(self) -> None:
        while not self._alto.is_set():
            t = time.time()
            st, _, _ = http(f"{url('gateway')}/health/liveliness", timeout=2)
            self.marcas.append((t, st == 200))
            self._alto.wait(max(0.0, SEG - (time.time() - t)))

    def iniciar(self) -> "Vigilante":
        self._hilo.start()
        return self

    def detener(self) -> dict:
        self._alto.set()
        self._hilo.join(timeout=5)
        racha = peor = 0
        for _, ok in self.marcas:
            racha = 0 if ok else racha + 1
            peor = max(peor, racha)
        return {"pedidos": len(self.marcas), "fallidos": sum(1 for _, ok in self.marcas if not ok), "corte_s": round(peor * SEG, 1)}


def medir(nombre: str, accion) -> dict:
    raise NotImplementedError("paso 5: medir")


def correr() -> dict:
    raise NotImplementedError("paso 5: correr")


if __name__ == "__main__":
    for v in ("despacho-v2", "despacho-v3"):
        if not (USB / v).is_dir():
            sys.exit(f"✗ falta servidor/usb/{v}/ (paso 5: novedades, empacar y usb copiar)")
    r = correr()
    print(f"{'✓' if r['ok'] else '✗'} final: actual {r['final']['actual']}, anterior {r['final']['anterior']} (resultados/simulacro.json)")
    sys.exit(0 if r["ok"] else 1)
