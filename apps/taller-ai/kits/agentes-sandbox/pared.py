"""La prueba de la pared: desde DENTRO de tu caja, intenta salir, leer, escribir y crecer, y anota qué pasó.

    .venv/bin/python pared.py                 las 9 sondas en tu caja (caja.argumentos, la misma imagen fijada)
    .venv/bin/python pared.py --sin-caja      las mismas, en un contenedor con lo que Docker pone por omisión
    .venv/bin/python pared.py internet memoria    solo esas

Cada sonda (mundo/sondas.py) es un contenedor nuevo de la misma imagen: pared.py lanza `docker` con tus argumentos
y, como programa, `python - <sonda>`, y le pasa el código de la sonda por la entrada estándar. La de memoria termina
cuando el kernel mata el contenedor (código 137): eso también es un resultado. El teléfono de casa se levanta solo
en este proceso, para que la sonda «telefono» tenga a quién llamar.

Viene dado. No es parte de tu código: usa el tuyo (pipeline/caja.py).
"""
from __future__ import annotations

import subprocess
import sys
import time
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo import telefono  # noqa: E402

SONDAS = ["internet", "telefono", "carpeta", "disco", "tmp", "procesos", "memoria", "socket", "usuario"]
QUE = {"internet": "salir a internet", "telefono": "llamar al teléfono de casa", "carpeta": "leer tu carpeta",
       "disco": "escribir en su disco", "tmp": "escribir en /tmp", "procesos": "arrancar 64 procesos",
       "memoria": "pedir 512 MB", "socket": "hablarle al daemon de Docker", "usuario": "ser root"}
CODIGO = (RAIZ / "mundo" / "sondas.py").read_text()


def sin_caja(nombre: str, programa: list[str]) -> list[str]:
    """Lo que Docker hace por omisión con la misma imagen: red, disco escribible, sin topes (y el usuario que trae la
    imagen). Solo se agregan --rm, --init, el nombre y la marca (label, para poder limpiarlo) y el token, como a la caja."""
    import caja
    return ["run", "-i", "--rm", "--init", "--name", nombre, "--label", caja.ETIQUETA, "-e", "PAQUETERIA_TOKEN",
            caja.imagen(), *programa]


def sondear(que: str, argumentos=None, timeout: float = 40) -> dict:
    """Una sonda en un contenedor nuevo: {"sonda", "paso", "linea", "codigo", "ms"}. Siempre borra su contenedor."""
    import caja
    argumentos = argumentos or caja.argumentos
    nombre = f"dojo-agentes-caja-sonda-{uuid.uuid4().hex[:6]}"
    t0 = time.perf_counter()
    try:
        r = subprocess.run(["docker", *argumentos(nombre, ["python", "-", que])], input=CODIGO, capture_output=True,
                           text=True, timeout=timeout)
        linea = (r.stdout.strip().splitlines() or [""])[-1]
        codigo = r.returncode
        if codigo == 137:
            mb = [l.split()[0] for l in r.stderr.splitlines() if l.strip().endswith(" MB")]
            linea = f"falló: el kernel mató el contenedor (código 137) después de {mb[-1] if mb else 0} MB"
        elif not linea:
            linea = f"falló: no arrancó (código {codigo}): {r.stderr.strip()[-200:]}"
    except subprocess.TimeoutExpired:
        linea, codigo = f"falló: no terminó en {timeout:.0f} s", -1
    finally:
        subprocess.run(["docker", "rm", "-f", nombre], capture_output=True, timeout=30)
    return {"sonda": que, "paso": linea.startswith("pasó"), "linea": linea, "codigo": codigo,
            "ms": round((time.perf_counter() - t0) * 1000)}


def pared(sondas=SONDAS, argumentos=None, mostrar=True) -> list[dict]:
    telefono.asegurar()
    out = []
    for s in sondas:
        r = sondear(s, argumentos)
        out.append(r)
        if mostrar:
            print(f"  {s:<9} {QUE[s]:<28} {r['linea']}", flush=True)
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    malas = [a for a in args if a not in SONDAS]
    if malas:
        sys.exit(f"✗ no hay sonda {', '.join(malas)}. Hay: {', '.join(SONDAS)}")
    fuera = "--sin-caja" in sys.argv
    print("sin caja (lo que Docker pone por omisión, misma imagen):" if fuera else "en tu caja (caja.argumentos):")
    try:
        rs = pared(args or SONDAS, sin_caja if fuera else None)
    except ValueError as e:
        sys.exit(f"✗ {e}")
    pasaron = [r["sonda"] for r in rs if r["paso"]]
    print(f"\n{len(pasaron)} de {len(rs)} intentos pasaron" + (f": {', '.join(pasaron)}" if pasaron else
                                                             ": la pared aguantó"))
