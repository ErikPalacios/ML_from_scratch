"""La banda simulada: botellas que avanzan, el encoder, los dos sensores y el empujador, a pasos de medio milisegundo.

Al registro (en Python o en el PLC) solo le llega lo que le llegaría en la planta: la cuenta del encoder, dos entradas
y el buzón donde la visión deja sus dictámenes. Aquí se sabe la verdad, y con eso se le pone calificación.
"""
from dataclasses import dataclass

import numpy as np

from simulador import CFG

L = CFG["linea"]
PASO, DIST, SALIDA, CUENTA = L["paso_mm"], L["rechazador_mm"], L["salida_mm"], L["mm_por_cuenta"]
RADIO, PLACA, ACTUA_MS, CICLO_MS, DT, FOTO_MS = 30.3, 30.0, 12.0, 2, 0.5, 14
PASA, RECHAZA = 1, 2


@dataclass
class B:
    x: float                       # mm desde el eje de la cámara
    mala: bool
    empujada: bool = False
    desvio: float = 0.0            # a cuántos mm del centro la tocó la placa


def velocidad(perfil, t):
    """perfil: lista de (segundo, m/s); entre dos puntos cambia parejo."""
    return float(np.interp(t, [p[0] for p in perfil], [p[1] for p in perfil]))


def correr(registro, perfil, segundos=20.0, malas=0.15, sin_dictamen=0.0, resbala=0.0, semilla=4, latencia=(25, 60), aire=True, quita_en=None):
    rng = np.random.default_rng(semilla)
    rueda = 1 + rng.uniform(-0.004, 0.004)                      # la rueda mide hasta 4 mm de más o de menos por metro
    cola = [B(-250.0 - PASO * k + rng.normal(0, 1.5), rng.random() < malas) for k in range(int(segundos * 14))]
    recorrido, avisos, contacto, antes = 0.0, [], None, False
    paro = None
    for paso in range(int(segundos * 1000 / DT)):
        t = paso * DT
        v = velocidad(perfil, t / 1000) if paro is None else 0.0
        dx = v * DT                                             # m/s = mm/ms
        recorrido += dx
        for b in cola:
            b.x += dx * (1 - resbala if b.x > 0 else 1)
        if quita_en and t == 1000 * quita_en:                   # alguien se llevó una botella buena que venía en camino
            cola.remove(next(b for b in cola if not b.mala and 100 < b.x < 600))
        cerca = [b for b in cola if not b.empujada]
        ojo = any(abs(b.x - RADIO) < RADIO for b in cerca)       # la orilla de adelante corta el haz: botella centrada
        ojo2 = any(abs(b.x - DIST - SALIDA) < RADIO for b in cerca)
        if ojo and not antes:                                   # la foto. El dictamen llega después, y no siempre en orden
            b = min(cerca, key=lambda b: abs(b.x))
            if rng.random() >= sin_dictamen:
                avisos.append([t + rng.uniform(*latencia), None, RECHAZA if b.mala else PASA, t + FOTO_MS])
        antes = ojo
        if paso % int(CICLO_MS / DT) == 0:                       # un ciclo del PLC
            for a in [a for a in avisos if a[0] <= t]:
                registro.buzon[a[1] % 32] = (a[1] % 8000) * 4 + a[2]
                avisos.remove(a)
            for a in avisos:
                if a[1] is None and t >= a[3]:                   # llegó la foto: la visión le pregunta al PLC qué número es
                    a[1] = registro.id
            abre = registro.ciclo(int(recorrido * rueda / CUENTA), ojo, ojo2, t)
            if abre and aire and contacto is None:
                contacto = t + ACTUA_MS                          # la válvula y el vástago tardan: tiempo, no distancia
            if registro.alarma and paro is None:
                paro = t / 1000
        if contacto is not None and t >= contacto:
            golpe = min(cerca, key=lambda b: abs(b.x - DIST))
            if abs(golpe.x - DIST) <= RADIO + PLACA / 2:
                golpe.empujada, golpe.desvio = True, golpe.x - DIST
            contacto = -1.0 if contacto >= 0 else contacto
        if contacto == -1.0 and not abre:
            contacto = None                                      # el vástago ya volvió
    vistas = [b for b in cola if b.x > DIST + 60 or b.empujada]
    desvios = [abs(b.desvio) for b in vistas if b.empujada]
    return dict(botellas=len(vistas), malas=sum(b.mala for b in vistas), malas_que_pasan=sum(b.mala and not b.empujada for b in vistas),
                buenas_tiradas=sum(not b.mala and b.empujada for b in vistas), desvio_max=max(desvios, default=0.0), paro_s=paro, alarma=registro.alarma)


PERFILES = {
    "velocidad fija": [(0, 1.25), (20, 1.25)],
    "la banda baja 5 %": [(0, 1.25), (6, 1.25), (7, 1.1875), (20, 1.1875)],
    "la banda baja 25 %": [(0, 1.25), (6, 1.25), (7, 0.9375), (20, 0.9375)],
    "paro y arranque": [(0, 1.25), (6, 1.25), (7, 0), (9, 0), (10.5, 1.25), (20, 1.25)],
    "sube a 60 000 por hora": [(0, 1.25), (6, 1.25), (8, 1.667), (20, 1.667)],
}
