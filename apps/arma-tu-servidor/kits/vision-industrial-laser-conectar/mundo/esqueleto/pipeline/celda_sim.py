# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""La lógica de plc/celda.st, renglón por renglón, contra una banda simulada:  uv run celda_sim.py"""
from dataclasses import dataclass, field

DT, PULSOS_MM, PLAZO, AL_EMPUJE, TAPADA, TOPE = 0.01, 10, 550, 660, 305, 2**32
EMPUJADOR, LARGO = 510, 300                              # mm desde la fotocelda; largo de la pieza


# region celda
@dataclass
class Celda:
    Muerta: bool = True
    Vaciar: bool = True
    Pide: int = 0
    Pieza: int = 0
    Enterado: int = 0
    Ng: int = 0
    Mete: int = 0
    Saca: int = 0
    Turno: int = 0
    Entro: int = 0
    Cola: list = field(default_factory=lambda: [0] * 8)
    Buena: list = field(default_factory=lambda: [False] * 8)
    latido = quieto = golpe = 0
    foto = boton = False
    Empuja = MarchaBanda = False

    def ciclo(s, fotocelda, pulsos, latido, estado, res_pieza, resultado, reponer=False, seguridad=True, avance=False):
        s.quieto = s.quieto + DT if latido == s.latido else 0
        s.latido, sin_latido = latido, s.quieto >= 1.0
        if sin_latido or estado == 0 or s.Ng >= 3:
            s.Muerta = True
        if not seguridad or (avance and s.Muerta):
            s.Muerta = s.Vaciar = True
        flanco, s.boton = reponer and not s.boton, reponer
        if flanco and not sin_latido and estado != 0 and seguridad and not (s.Vaciar and fotocelda):
            if s.Vaciar:
                s.Saca, s.Pide, s.Enterado = s.Mete, 0, 1
            s.Muerta, s.Vaciar, s.Ng = False, False, 0

        flanco, s.foto = fotocelda and not s.foto, fotocelda
        if flanco:
            s.Entro = pulsos
        if flanco and not s.Vaciar:
            s.Cola[s.Mete], s.Buena[s.Mete] = (pulsos + AL_EMPUJE * PULSOS_MM) % TOPE, False
            # HUECO 1: si la visión todavía debe una respuesta (Pide == 1), esta pieza viene muy pegada: para la banda (Muerta).
            #          Si no, pídela: anota su lugar en Turno, dale el número que sigue, borra Enterado y levanta Pide
            raise NotImplementedError("falta el hueco 1 de Celda.ciclo(): pedir la medida")
            s.Mete = (s.Mete + 1) % 8
        if fotocelda and not s.Vaciar and (pulsos - s.Entro) % TOPE > TAPADA * PULSOS_MM:
            s.Muerta = s.Vaciar = True

        if s.Pide == 1:
            # HUECO 2: si ya hay resultado (estado 3) y trae el número de ESTA pieza, anota en Buena[Turno] si pasa, lleva la
            #          cuenta de malas seguidas en Ng y cierra el trato: Pide 0, Enterado 1.
            #          Si no, y ya pasaron más de PLAZO mm de banda desde que entró, cuenta como mala y cierra el trato igual
            raise NotImplementedError("falta el hueco 2 de Celda.ciclo(): leer la respuesta")

        llego = s.Saca != s.Mete and (pulsos - s.Cola[s.Saca]) % TOPE < 2**31
        if llego and s.Buena[s.Saca]:
            s.Saca, llego = (s.Saca + 1) % 8, False
        s.golpe = s.golpe + DT if llego and not s.Muerta else 0
        s.Empuja = 0 < s.golpe < 0.4
        if s.golpe >= 0.4:
            s.Saca = (s.Saca + 1) % 8
        s.MarchaBanda = seguridad and (not s.Muerta or avance)
# endregion


def correr(piezas, v=100.0, muda=(), muere=None, repone=(0.1,), vacia=None, puerta=None, segundos=25, pulso0=TOPE - 3000):
    """`piezas`: (dónde empieza, resultado que da la visión). Regresa qué fue de cada una y cuántos segundos estuvo parada la banda."""
    c, x, movida = Celda(), [-p for p, _ in piezas], 0.0
    fin, estirado, latido, res, antes = [None] * len(piezas), 0.0, 0, (1, 0, 0), 0
    pedida, listo = 0.0, None
    for i in range(int(segundos / DT)):
        t = i * DT
        viva = not (muere and muere[0] <= t < muere[1])
        if vacia is not None and abs(t - vacia) < DT / 2:                    # el operador quita todo lo que hay en la celda
            fin = ["a mano" if f is None and x[k] > 0 else f for k, f in enumerate(fin)]
        aqui = [k for k, f in enumerate(fin) if f is None]
        if viva and i % 20 == 0:
            latido += 1
        if c.Pide and c.Pieza != antes:                                       # la visión: 370 mm de fotos y 0.32 s de cuenta
            antes, pedida, listo = c.Pieza, movida, None
            de = min((k for k in aqui if x[k] >= 0), key=lambda k: x[k], default=None)
        if viva and antes and res[1] != antes and movida - pedida >= 370 and antes not in muda:
            listo = listo if listo is not None else t + 0.32
            if t >= listo:
                res = (3, antes, piezas[de][1])
        elif c.Enterado and viva:
            res = (1, res[1], 0)
        c.ciclo(any(0 <= x[k] <= LARGO for k in aqui), int(pulso0 + movida * PULSOS_MM) % TOPE, latido, *res,
                reponer=any(r <= t < r + 0.3 for r in repone), seguridad=not (puerta and puerta[0] <= t < puerta[1]))
        estirado = estirado + DT if c.Empuja else 0.0
        for k in aqui:
            if estirado >= 0.3 and x[k] - LARGO < EMPUJADOR < x[k]:           # un golpe a medias no saca a nadie
                fin[k] = "apartada"
            elif x[k] - LARGO > EMPUJADOR + 60:
                fin[k] = "pasó"
        if c.MarchaBanda:
            movida += v * DT
            x = [a + v * DT for a in x]
    return fin, segundos - movida / v, c


CASOS = [
    ("buena, mala, buena", dict(piezas=[(100, 1), (700, 2), (1300, 1)])),
    ("banda a 40 mm/s", dict(piezas=[(100, 1), (700, 2)], v=40, segundos=40)),
    ("la segunda no tiene respuesta", dict(piezas=[(100, 1), (700, 1)], muda=(2,))),
    ("la visión muere a medio golpe", dict(piezas=[(100, 2), (700, 1)], muere=(6.85, 11), repone=(0.1, 12))),
    ("dos con 100 mm de hueco", dict(piezas=[(100, 1), (500, 1)], repone=(0.1, 9))),
    ("dos pegadas, sin hueco", dict(piezas=[(100, 1), (400, 1), (1300, 1)], repone=(0.1, 6, 9), vacia=8, segundos=35)),
    ("nadie oprime Reponer", dict(piezas=[(100, 1)], repone=())),
    ("abren la puerta y la vacían", dict(piezas=[(100, 1), (700, 1)], puerta=(3, 6), vacia=5, repone=(0.1, 4, 7))),
]

if __name__ == "__main__":
    print(f"{'':<32}{'banda parada':>14}   qué fue de cada pieza")
    for nombre, caso in CASOS:
        fin, parada, _ = correr(**caso)
        print(f"{nombre:<32}{parada:>12.1f} s   {', '.join(f or 'no se movió' for f in fin)}")
