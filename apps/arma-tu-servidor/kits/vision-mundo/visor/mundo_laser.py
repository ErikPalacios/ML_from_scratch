"""El mundo simulado del láser, conectado al visor. Lo trae el kit: tú no lo escribes ni lo cambias.

Le enseña a la escena cómo es la pieza de verdad y en qué milímetro va la banda. Tu programa no recibe nada de esto: así
la escena puede poner, lado a lado, la pieza real y lo que tú mediste.

    cam = mirar(CamaraSim(cfg), v)
"""
import base64

import numpy as np

A_LO_LARGO, A_LO_ANCHO = 1001, 61                      # la malla de la pieza en la escena: cada 0.3 mm, para que se vean las escamas


def _ancho():
    """Los mismos 61 lugares que usa la escena: juntos en el cordón y separados en la placa."""
    u = np.arange(A_LO_ANCHO) / 30 - 1
    a = np.abs(u)
    return np.sign(u) * np.where(a < 0.72, a / 0.72 * 8.5, 8.5 + (a - 0.72) / 0.28 * 21.5)


def pieza_real(v, pieza, desde=0.0):
    """Le dice al visor cómo es la pieza de verdad. `desde`: a cuántos mm de la orilla empieza la primera foto."""
    z = pieza.superficie(np.linspace(0, pieza.largo, A_LO_LARGO), _ancho())
    v.mundo_pieza({
        "nombre": pieza.nombre, "largo": pieza.largo, "desde": desde,
        "real": base64.b64encode(np.clip(np.rint(z * 1000), -32767, 32767).astype("<i2").tobytes()).decode(),
        "manchas": [list(d[1:5]) for d in pieza.defectos if d[0] == "hollín"],
    })


def mirar(cam, v):
    posiciones, pasar, vistas = cam.posiciones, cam.pasar, {}

    def con_vista_posiciones(*a, **k):
        vistas["s"] = posiciones(*a, **k)
        return vistas["s"]

    def con_vista_pasar(pieza, velocidad=None, reloj=False, margen=2.0):
        pieza_real(v, pieza, -margen)
        paso, vacios = cam.cfg["banda"]["pulso"], int(margen / cam.cfg["banda"]["pulso"])
        for i, img in enumerate(pasar(pieza, velocidad, reloj, margen)):
            s, k = vistas["s"], i - vacios
            v.mundo_avance(s[k] if 0 <= k < len(s) else k * paso if k < 0 else pieza.largo + (k - len(s)) * paso)
            yield img

    cam.posiciones, cam.pasar = con_vista_posiciones, con_vista_pasar
    return cam


class _SinMoteado:
    """El mismo azar de la cámara, pero con el moteado del láser apagado."""

    def __init__(self, rng):
        self._rng = rng

    def __getattr__(self, k):
        return getattr(self._rng, k)

    def gamma(self, forma, escala, tam):
        return np.ones(tam)


def sin_moteado(cam):
    """Apaga el grano que pone la luz láser. Un láser de verdad no se deja: sirve para ver un error a la vez."""
    cam.rng = _SinMoteado(cam.rng)
    return cam
