"""Comparar lo que escribes con la respuesta exacta: sin pelear por espacios, comas de miles o mayúsculas."""

from __future__ import annotations

import re

SI = {"si", "sí", "s", "yes", "y", "true", "verdadero"}
NO = {"no", "n", "false", "falso"}


def _texto(valor: str) -> str:
    valor = valor.strip().strip("`'\"").strip()
    return " ".join(valor.lower().split())


def respuesta_correcta(escrita: str, correcta) -> bool:
    if isinstance(correcta, bool):
        return _texto(escrita) in (SI if correcta else NO)
    if isinstance(correcta, int):
        limpia = re.sub(r"(?<=\d)[,_ ](?=\d{3}\b)", "", escrita.strip())
        numeros = re.findall(r"-?\d+", limpia)
        return len(numeros) >= 1 and int(numeros[0]) == correcta
    if isinstance(correcta, float):
        try:
            return abs(float(escrita.strip().replace(",", "")) - correcta) <= 0.05 * max(1.0, abs(correcta))
        except ValueError:
            return False
    if isinstance(correcta, (list, tuple)):
        partes = [p for p in re.split(r"[,\s]+", escrita.strip()) if p]
        return [p.lower() for p in partes] == [str(c).lower() for c in correcta]
    return _texto(escrita) == _texto(str(correcta))


def mostrar(correcta) -> str:
    if isinstance(correcta, bool):
        return "sí" if correcta else "no"
    if isinstance(correcta, (list, tuple)):
        return ", ".join(map(str, correcta))
    return str(correcta)


def normalizar_salida(texto: str) -> list[str]:
    """Para Predice: cada línea sin espacios de sobra; las líneas vacías del final no cuentan."""
    lineas = [" ".join(l.split()) for l in texto.splitlines()]
    while lineas and not lineas[-1]:
        lineas.pop()
    return lineas
