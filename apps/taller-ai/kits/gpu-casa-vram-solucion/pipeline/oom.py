"""El OOM, leído: qué pidió PyTorch, cuánto había, y por qué no cupo. Sin GPU y sin PyTorch.

    python pipeline/oom.py                              # el mensaje de entrada/medicion-cruda.txt (sección «### oom»)
    python pipeline/oom.py --muestra fragmentado        # uno de mundo/muestras/oom/

Contrato:
- a_mib(cantidad) → float: «98.00 MiB» → 98.0, «5.81 GiB» → 5949.44, «512.00 KiB» → 0.5, «20 bytes» → 0.0 (a 4 decimales). Así escribe
  PyTorch los tamaños (en potencias de 2: 1 GiB = 1024 MiB). Otra unidad → ValueError.
- leer(mensaje) → dict con pedido_mib («Tried to allocate»), total_mib («total capacity»), libre_mib («of which … is free»),
  pytorch_mib («… is allocated by PyTorch»), sin_usar_mib («… is reserved by PyTorch but unallocated») y proceso_mib
  («this process has … memory in use»; None si no viene: la saca de NVML, y en WSL o en un contenedor puede faltar o ser
  de otro PID). Un mensaje que no es el OOM de PyTorch → ValueError que dice «out of memory».
- explicar(o) → dict: fuera_mib (total − libre − pytorch − sin_usar: lo que ocupa todo lo que no es tu PyTorch: Windows, el
  contexto de CUDA, otros programas), causa («fragmentacion» si lo apartado sin usar alcanzaba para lo pedido, porque entonces
  sí había memoria pero en pedazos; si no, «no-cabe») y texto (2 o 3 frases que se le dicen a una persona).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import MEDICION_CRUDA, MUESTRAS, leer_texto, secciones  # noqa: E402

UNIDADES = {"bytes": 1 / 2**20, "B": 1 / 2**20, "KiB": 1 / 1024, "MiB": 1.0, "GiB": 1024.0}
NUM = r"([\d.]+ (?:bytes|B|KiB|MiB|GiB))"


def a_mib(cantidad: str) -> float:
    n, u = cantidad.split()
    if u not in UNIDADES:
        raise ValueError(f"unidad «{u}»: PyTorch escribe bytes, KiB, MiB o GiB")
    return round(float(n) * UNIDADES[u], 4)


def leer(mensaje: str) -> dict:
    if "CUDA out of memory" not in mensaje:
        raise ValueError("no es el mensaje de «CUDA out of memory» de PyTorch")
    def uno(patron: str, requerido: bool = True):
        m = re.search(patron, mensaje)
        if not m:
            if requerido:
                raise ValueError(f"el mensaje de out of memory no trae «{patron}»")
            return None
        return a_mib(m.group(1))
    return {"pedido_mib": uno(r"Tried to allocate " + NUM),
            "total_mib": uno(r"total capacity of " + NUM),
            "libre_mib": uno(r"of which " + NUM + r" is free"),
            "pytorch_mib": uno(NUM + r" is allocated by PyTorch"),
            "sin_usar_mib": uno(NUM + r" is reserved by PyTorch but unallocated"),
            "proceso_mib": uno(r"this process has " + NUM + r" memory in use", requerido=False)}


def explicar(o: dict) -> dict:
    fuera = round(o["total_mib"] - o["libre_mib"] - o["pytorch_mib"] - o["sin_usar_mib"], 1)
    frag = o["sin_usar_mib"] >= o["pedido_mib"]
    texto = (f"PyTorch pidió {o['pedido_mib']:.1f} MiB más y la GPU solo tenía {o['libre_mib']:.1f} MiB libres de {o['total_mib']:.0f}. "
             f"Tus tensores ocupaban {o['pytorch_mib']:.1f} MiB y el allocator tenía {o['sin_usar_mib']:.1f} MiB apartados sin usar; "
             f"los otros {fuera:.1f} MiB no son de PyTorch: Windows, el contexto de CUDA y cualquier otro programa. ")
    if frag:
        texto += ("Lo apartado sin usar alcanzaba para lo pedido, pero en pedazos: es fragmentación. Prueba "
                  "PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True antes de bajar el batch.")
    else:
        texto += "No es fragmentación: no cabe. Baja el batch (o acumula gradientes, estación 4)."
    return {"fuera_mib": fuera, "causa": "fragmentacion" if frag else "no-cabe", "texto": texto}


def mensaje_de(texto: str) -> str:
    s = secciones(texto).get("oom", [])
    m = next((l.split("=", 1)[1] for l in s if l.startswith("mensaje=")), None)
    if m is None:
        raise ValueError("la captura no trae un OOM («### oom» sin mensaje=): ¿la escalera nunca llenó la GPU?")
    return m


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--muestra", help="un mensaje de mundo/muestras/oom/ (sin .txt)")
    a = ap.parse_args()
    msj = leer_texto(MUESTRAS / "oom" / f"{a.muestra}.txt").strip() if a.muestra else mensaje_de(leer_texto(MEDICION_CRUDA))
    try:
        o = leer(msj)
    except ValueError as x:
        sys.exit(f"✗ {x}\n{msj[:200]}")
    e = explicar(o)
    for k, v in o.items():
        print(f"{k:<14} {v if v is not None else '(no viene)'}")
    print(f"{'fuera_mib':<14} {e['fuera_mib']}\n{'causa':<14} {e['causa']}\n\n{e['texto']}")


if __name__ == "__main__":
    main()
