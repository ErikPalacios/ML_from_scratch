"""Lo que escribiste en la estación 11: viene dado. Cambiar de índice sin reiniciar la API. El Vivo mira a dónde apunta el alias; si se movió, abre el índice nuevo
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _comun import INDICES, config, reloj  # noqa: E402
from alias import resolver  # noqa: E402


class Vivo:
    def __init__(self, alias: str, abrir=None):
        self.alias = alias
        self._abrir = abrir or self._abrir_de_verdad
        self._sirve = self._anterior = None        # Recuperadores abiertos
        self._error = self._fallido = None         # el último problema y con qué intento fue
        self._abierto_con: dict[str, int | None] = {}   # nombre → la fecha del manifiesto con que se abrió
        self._cambios: list[dict] = []
        self._una = threading.Lock()               # una revisión a la vez

    @staticmethod
    def _abrir_de_verdad(nombre: str):
        from recuperar import abrir

        return abrir(nombre=nombre)

    def tomar(self):
        return self._sirve

    @staticmethod
    def _manifiesto(nombre: str) -> int | None:
        man = INDICES / nombre / "manifiesto.json"
        return man.stat().st_mtime_ns if man.exists() else None

    def _intento(self, nombre: str) -> tuple:
        return nombre, self._manifiesto(nombre), config()["servicio"]["modelo_consulta"]

    def revisar(self) -> str:
        with self._una:
            t0 = time.perf_counter()
            nombre = resolver(self.alias)
            if self._sirve is not None and nombre == self._sirve.buscador.nombre:
                self._error = self._fallido = None
                return "igual"
            if nombre is None:
                self._error = f"el alias {self.alias} no apunta a ningún índice"
                return "error"
            man = self._manifiesto(nombre)
            abierto = self._anterior is not None and nombre == self._anterior.buscador.nombre and man == self._abierto_con.get(nombre)
            if abierto:
                nuevo = self._anterior
            else:
                intento = self._intento(nombre)
                if intento == self._fallido:
                    return "error"
                try:
                    nuevo = self._abrir(nombre)
                    nuevo.recuperar(config()["vivo"]["calentar"], None)
                except Exception as e:  # noqa: BLE001 — lo que sea: el que sirve se queda
                    self._error, self._fallido = f"{type(e).__name__}: {e}", intento
                    return "error"
                self._abierto_con[nombre] = man
            viejo = self._sirve
            self._sirve, self._anterior = nuevo, viejo      # el cambio: una referencia por otra
            self._error = self._fallido = None
            self._cambios.append({"de": viejo.buscador.nombre if viejo else None, "a": nombre, "abierto": abierto,
                                  "ms": round((time.perf_counter() - t0) * 1000, 1), "cuando": reloj()})
            return "cambio"

    def estado(self) -> dict:
        s, a = self._sirve, self._anterior
        return {"alias": self.alias, "alias_dice": resolver(self.alias), "sirviendo": s.buscador.nombre if s else None,
                "anterior": a.buscador.nombre if a else None, "error": self._error, "cambios": list(self._cambios)}

    def seguir(self, cada_s: float) -> None:
        def vueltas():
            while True:
                time.sleep(cada_s)
                try:
                    antes = self._error
                    r = self.revisar()
                    if r == "cambio":
                        c = self._cambios[-1]
                        print(f"[vivo] {c['de']} → {c['a']} en {c['ms']:.0f} ms", flush=True)
                    elif r == "error" and self._error != antes:
                        print(f"[vivo] ✗ sigo con el de antes: {self._error}", flush=True)
                except Exception as e:  # noqa: BLE001 — el hilo no se muere
                    print(f"[vivo] ✗ {type(e).__name__}: {e}", flush=True)

        threading.Thread(target=vueltas, daemon=True, name="vivo").start()
