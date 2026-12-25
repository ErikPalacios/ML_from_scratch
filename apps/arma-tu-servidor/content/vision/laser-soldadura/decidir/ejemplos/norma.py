# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Dudar primero, con una báscula: el mismo orden de preguntas que decidir()."""
import math

TOPE = {"chica": (0.02, 50), "grande": (0.05, 200)}    # (parte del peso, máximo en gramos)


def revisa(gramos, caja, pesa_ok):
    if not pesa_ok or not math.isfinite(gramos):
        return "NO SÉ", ["la báscula no está lista"]
    parte, maximo = TOPE[caja]
    limite = min(parte * 1000, maximo)                 # tanto, pero nunca más de
    if gramos - 1000 > limite:
        return "MAL", [f"sobran {gramos - 1000:.0f} g y el límite es {limite:.0f}"]
    return "BIEN", []


print("sin lectura:     ", *revisa(float("nan"), "chica", True))
print("báscula apagada: ", *revisa(1000, "chica", False))
print("1,030 g:         ", *revisa(1030, "chica", True))
print("1,010 g:         ", *revisa(1010, "chica", True))
