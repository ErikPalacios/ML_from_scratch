"""Lo que tu código ya sabe ver, en el visor. Lo trae el kit.

    python3 visor/servidor.py --abrir     # en una terminal
    uv run correr.py ver                  # en otra; vuélvelo a correr cada vez que termines una función

Pasa una placa de 60 mm con un socavado y un poro. Dibuja con lo que ya escribiste, y lo que falta no sale:

    a_pixel      la línea limpia, donde la pones tú            sombra    la misma, con los pedazos que la cámara no ve
    cuadro       la foto completa, con su grano                parabola  la fila de la línea, con la primera receta
    extraer      la fila de la línea con la buena, y la nube de puntos
"""
import numpy as np

import pico
from mundo import camara
from pieza import Pieza, sombra
from visor import Visor
from visor.mundo_laser import pieza_real

PASO = 0.4             # mm entre foto y foto: aquí no se mide, con una de cada cuatro se ve bien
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


if __name__ == "__main__":
    cam, s = camara(), np.arange(0, PLACA.largo, PASO)
    col, o, c = np.arange(cam.c["columnas"]), cam.o, cam.c
    z, rho = PLACA.superficie(s, cam.y), PLACA.reflectancia(s, cam.y)
    nada = np.zeros(z.shape, bool)
    tapado = hecha(sombra, z, PASO, c["angulo"])
    con_foto = hecha(cam.cuadro, z[0], rho[0], nada[0]) is not None
    prueba = np.zeros((c["filas"], c["columnas"]), np.uint8)
    prueba[80] = 200
    pico_de = next((f for f in (lambda im: pico.extraer(im)[0], pico.parabola) if hecha(f, prueba) is not None), None)
    v = Visor(paso=PASO, nombre="ver")
    if not v.abierto:
        print("El visor no está prendido, así que nadie lo va a ver. En otra terminal: python3 visor/servidor.py --abrir")
    pieza_real(v, PLACA)
    for i, si in enumerate(s):
        v.mundo_avance(si)
        t = nada[i] if tapado is None else tapado[i]
        img = cam.cuadro(z[i], rho[i], t) if con_foto else linea_limpia(cam, z[i], t)
        v.imagen(img)
        if pico_de:
            fila = pico_de(img)
            v.linea(fila)
            v.perfil((col - (len(col) - 1) / 2) * o.px, ((c["filas"] - 1) / 2 - fila) * o.fila_mm)     # la cuenta corta: la estación que sigue la afina
        else:
            v.perfil(np.zeros(0), np.zeros(0))                                                         # la foto avanza; la nube todavía no
    if v.abierto:
        print("Al final el visor dice «Nadie contestó»: es cierto, decidir es de la estación que sigue.")
    print("foto:  " + ("la tuya, con su grano" if con_foto else "solo la línea, donde la pone tu a_pixel()"))
    print("sombra: " + ("ya se nota" if tapado is not None else "todavía no: falta sombra()"))
    print("nube:  " + ("con " + ("extraer()" if pico_de is not pico.parabola else "parabola()") if pico_de else "todavía no: falta parabola() o extraer()"))
