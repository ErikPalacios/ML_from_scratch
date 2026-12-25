"""Lo que tu código ya sabe ver, en el visor. Lo trae el kit.

    python3 visor/servidor.py --abrir     # en una terminal
    uv run correr.py ver                  # en otra; vuélvelo a correr cada vez que termines una función

Pasa una placa de 60 mm con un socavado y un poro, despacio para que la veas. Dibuja con lo que ya escribiste, y lo que falta
no sale:

    a_pixel      la línea limpia, donde la pones tú            sombra    la misma, con los pedazos que la cámara no ve
    cuadro       la foto completa, con su grano                parabola  la fila de la línea, con la primera receta
    extraer      la fila de la línea con la buena, y la nube de puntos

Para comparar recetas con la misma placa:

    uv run correr.py ver --receta pixel               # el píxel más brillante, sin fracciones. También: parabola, extraer
    uv run correr.py ver --receta pixel --sin-grano   # apaga el moteado del láser. Uno de verdad no se deja

Y para ver solo el poro, muy despacio:

    uv run correr.py ver --poro
"""
import argparse
import time

import numpy as np

import pico
from mundo import camara
from pieza import Pieza, sombra
from visor import Visor
from visor.mundo_laser import pieza_real, sin_moteado

RITMO = 0.04           # segundos por foto cuando el visor está prendido: la placa completa pasa en unos 6
PASO = 0.4             # mm entre foto y foto: aquí no se mide, con una de cada cuatro se ve bien
EL_PORO = (40.0, 45.0, 0.1, 0.12)          # de qué mm a qué mm, cada cuántos mm y cuántos segundos por foto
PLACA = Pieza("placa con dos defectos", [("socavado", 12, 28, 0.75, 1), ("poro", 42, 0.8, 1.8, 1.4)], largo=60)


def hecha(f, *a):
    """Lo que regresa tu función, o None si todavía está vacía."""
    try:
        return f(*a)
    except NotImplementedError:
        return None


def linea_limpia(cam, z, tapado):
    """La foto más simple: en cada columna, luz alrededor de la fila que dice tu a_pixel()."""
    fila = cam.o.a_pixel(cam.y, z)[1]
    img = 3 + 180 * np.exp(-(((np.arange(cam.c["filas"])[:, None] - fila) / cam.o.sigma) ** 2) / 2)
    return np.where(tapado, 3, img).clip(0, 255).astype(np.uint8)


RECETAS = {"extraer": lambda im: pico.extraer(im)[0], "parabola": pico.parabola, "pixel": lambda im: im.argmax(0).astype(float)}


if __name__ == "__main__":
    a = argparse.ArgumentParser(prog="uv run correr.py ver")
    a.add_argument("--receta", choices=RECETAS, help="con cuál se busca la línea; si no dices, la mejor que ya escribiste")
    a.add_argument("--sin-grano", action="store_true", help="apaga el moteado del láser, para ver un error a la vez")
    a.add_argument("--poro", action="store_true", help="solo los 5 mm del poro, muy despacio")
    a = a.parse_args()
    desde, hasta, PASO, RITMO = EL_PORO if a.poro else (0, PLACA.largo, PASO, RITMO)
    cam, s = camara(), np.arange(desde, hasta, PASO)
    if a.sin_grano:
        sin_moteado(cam)
    col, o, c = np.arange(cam.c["columnas"]), cam.o, cam.c
    z, rho = PLACA.superficie(s, cam.y), PLACA.reflectancia(s, cam.y)
    nada = np.zeros(z.shape, bool)
    tapado = hecha(sombra, z, PASO, c["angulo"])
    con_foto = hecha(cam.cuadro, z[0], rho[0], nada[0]) is not None
    prueba = np.zeros((c["filas"], c["columnas"]), np.uint8)
    prueba[80] = 200
    receta = next((n for n in ([a.receta] if a.receta else ["extraer", "parabola"]) if hecha(RECETAS[n], prueba) is not None), None)
    if a.receta and not receta:
        raise SystemExit(f"Todavía no se puede: {a.receta}() está vacía")
    v = Visor(paso=PASO, nombre="ver")
    if not v.abierto:
        print("El visor no está prendido, así que nadie lo va a ver. En otra terminal: python3 visor/servidor.py --abrir")
    pieza_real(v, PLACA)
    inicio = time.monotonic()
    for i, si in enumerate(s):
        if v.abierto:
            time.sleep(max(0, inicio + i * RITMO - time.monotonic()))
        v.mundo_avance(si)
        t = nada[i] if tapado is None else tapado[i]
        img = cam.cuadro(z[i], rho[i], t) if con_foto else linea_limpia(cam, z[i], t)
        v.imagen(img)
        if receta:
            fila = RECETAS[receta](img)
            v.linea(fila)
            v.perfil((col - (len(col) - 1) / 2) * o.px, ((c["filas"] - 1) / 2 - fila) * o.fila_mm, s_mm=si)     # la cuenta corta: la estación que sigue la afina
        else:
            v.perfil(np.zeros(0), np.zeros(0), s_mm=si)                                                         # la foto avanza; la nube todavía no
    if v.abierto:
        print("Al final el visor dice «Nadie contestó»: es cierto, decidir es de la estación que sigue.")
    print("foto:   " + (f"la tuya, {'sin' if a.sin_grano else 'con su'} grano" if con_foto else "solo la línea, donde la pone tu a_pixel()"))
    print("sombra: " + ("ya se nota" if tapado is not None else "todavía no: falta sombra()"))
    print("nube:   " + ({"pixel": "con el píxel más brillante, sin fracciones"}.get(receta, f"con {receta}()") if receta else "todavía no: falta parabola() o extraer()"))
