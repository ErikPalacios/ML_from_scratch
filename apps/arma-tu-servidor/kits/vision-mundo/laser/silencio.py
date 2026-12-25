"""Cuánto se calla tu programa mientras hace la cuenta de una pieza. Lo trae el kit.

    uv run correr.py silencio                # una cuenta que tarda 1.2 s
    uv run correr.py silencio --tarda 0.5

La cuenta lenta es de mentiras: un sleep. El PLC detiene la banda si pasa 1 s sin que cambie el latido.
"""
import argparse
import time

from inspecciona import latiendo


def callado(cuenta):
    """Corre `cuenta(latir)` y regresa los segundos más largos que pasaron sin latir."""
    t = [time.monotonic()]
    cuenta(lambda: t.append(time.monotonic()))
    t.append(time.monotonic())
    return max(b - a for a, b in zip(t, t[1:])), len(t) - 2


if __name__ == "__main__":
    a = argparse.ArgumentParser(prog="uv run correr.py silencio")
    a.add_argument("--tarda", type=float, default=1.2, help="segundos que tarda la cuenta")
    a = a.parse_args()
    trabajo = lambda: time.sleep(a.tarda)
    print(f"una cuenta que tarda {a.tarda:g} s, y un PLC que espera 1 s\n")
    for nombre, cuenta in (("calcular y ya", lambda latir: trabajo()), ("con tu latiendo()", lambda latir: latiendo(trabajo, latir, 10.0))):
        try:
            s, n = callado(cuenta)
        except NotImplementedError:
            print(f"{nombre:<20}todavía está vacía: es del paso 4")
            continue
        print(f"{nombre:<20}{n:>3} latidos, {s:.2f} s callada   {'el PLC DETIENE la banda' if s >= 1 else 'la banda sigue'}")
