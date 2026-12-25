"""Lo que debe hacer la celda, grabado vuelta por vuelta con la solución. Lo trae el kit: así tu Celda de Python y tu
celda.st se comparan contra algo que no escribiste tú, y un mismo malentendido en las dos no se da la razón solo.

En la grabación pasa de todo: respuestas con el número de la pieza anterior, SIN MEDIDA, tres malas seguidas, respuestas
que llegan tarde o no llegan, un latido que se calla, el contador del encoder que da la vuelta y botones a destiempo.

    from traza import contra_celda, contra_region
    contra_celda(Celda)                        # None si todo es igual; si no, la primera diferencia, con palabras
    contra_region(texto_de_celda_st, "latido")  # lo mismo, con una sola región de tu celda.st
"""
import base64
import json
import zlib
from pathlib import Path

import numpy as np

ENTRADAS = ["fotocelda", "pulsos", "latido", "estado", "res_pieza", "resultado", "reponer", "seguridad", "avance"]
VARIABLES = ["Muerta", "Vaciar", "Ng", "Pide", "Pieza", "Enterado", "Turno", "Mete", "Saca", "Entro", "Buena"]      # Buena: 8 bits
SALIDAS = ["Empuja", "MarchaBanda"]
COLUMNAS = ENTRADAS + [f"{cuando} {v}" for cuando in ("latido", "pedir", "decidir", "final") for v in VARIABLES] + SALIDAS
EN_ST = {"Ng": "NgSeguidas"}
SI_NO = {"Muerta", "Vaciar", "Empuja", "MarchaBanda", "fotocelda", "reponer", "seguridad", "avance"}
DE_REGION = {                                   # región: (antes de ella, lo que ella deja)
    "latido": ("final", ["Muerta", "Vaciar", "Ng", "Pide", "Enterado", "Saca"]),
    "decidir": ("pedir", ["Buena", "Ng", "Pide", "Enterado"]),
}


def leer():
    d = json.loads((Path(__file__).resolve().parent / "traza_celda.json").read_text())
    t = np.frombuffer(zlib.decompress(base64.b64decode(d["datos"])), "<u4").reshape(len(COLUMNAS), -1)
    return dict(zip(COLUMNAS, (np.cumsum(x, dtype=np.uint32).tolist() for x in t)))        # se guardó cuánto cambia cada vuelta


def _valor(nombre, x):
    return bool(x) if nombre in SI_NO else x


def _bits(lista):
    return sum(1 << i for i, x in enumerate(lista) if x)


def _cuento(t, i, mal, tuyo, debe):
    """La diferencia, con lo que estaba pasando en esa vuelta."""
    pieza = t["pedir Pieza"][i]
    esta = {1: "lista", 2: "midiendo", 3: f"resultado {t['resultado'][i]} de la pieza {t['res_pieza'][i]}"}.get(t["estado"][i], "no lista")
    avanzo = (t["pulsos"][i] - t["pedir Entro"][i]) % 2**32 / 10
    if mal == "Buena":
        mal, tuyo, debe = f"Buena[{t['pedir Turno'][i]}]", *(bool(x >> t["pedir Turno"][i] & 1) for x in (tuyo, debe))
    return (f"vuelta {i}: {mal} te quedó en {_valor(mal, tuyo)} y debe quedar en {_valor(mal, debe)}. En ese momento: Pide = {t['pedir Pide'][i]}, "
            f"se mide la pieza {pieza}, la visión dice «{esta}», {avanzo:.0f} mm de banda desde que entró"
            + (", botón Reponer oprimido" if t["reponer"][i] else "") + ("" if t["seguridad"][i] else ", puerta abierta")
            + (f", latido {t['latido'][i]}" if mal in ("Muerta", "Vaciar") else "")
            + (f". Ojo: el contador del encoder ya regresó a 0. Entró en {t['pedir Entro'][i]:,} y ahora marca {t['pulsos'][i]:,}" if t["pulsos"][i] < t["pedir Entro"][i] and t["pedir Pide"][i] else "")
            + (". Las tres malas ya las revisa la parte de arriba de ciclo(), en la vuelta que sigue: aquí solo se cuentan" if mal == "Muerta" and tuyo and not debe and t["decidir Ng"][i] >= 3 else ""))


def contra_celda(Celda):
    """Corre tu Celda completa. Regresa None, o la primera diferencia."""
    t, c = leer(), Celda()
    for i in range(len(t["pulsos"])):
        c.ciclo(**{k: _valor(k, t[k][i]) for k in ENTRADAS})
        for v in [*VARIABLES, *SALIDAS]:
            debe, tuyo = t[v if v in SALIDAS else f"final {v}"][i], getattr(c, v)
            if (_bits(tuyo) if v == "Buena" else int(tuyo)) != debe:
                return _cuento(t, i, v, _bits(tuyo) if v == "Buena" else tuyo, debe)
    return None


def contra_region(texto, region):
    """Corre una sola región de tu celda.st. Lo que hacen las demás se toma de la grabación. Regresa None o la diferencia."""
    from leest import Programa
    t, p = leer(), Programa(texto, solo=region)
    antes, deja = DE_REGION[region]
    st = {"fotocelda": "Fotocelda", "pulsos": "PulsosBanda", "latido": "Latido", "estado": "Estado", "res_pieza": "ResPieza",
          "resultado": "Resultado", "reponer": "Reponer", "seguridad": "SeguridadOk", "avance": "Avance"}
    for i in range(len(t["pulsos"])):
        if i or antes != "final":                                       # en la primera vuelta valen los valores de VAR
            for v in VARIABLES:
                x = t[f"{antes} {v}"][i - (antes == "final")]
                p.v[EN_ST.get(v, v)] = [bool(x >> k & 1) for k in range(8)] if v == "Buena" else type(p.v[EN_ST.get(v, v)])(x)
        p.ciclo(**{st[k]: _valor(k, t[k][i]) for k in ENTRADAS})
        for v in deja:
            tuyo, debe = p.v[EN_ST.get(v, v)], t[f"{region} {v}"][i]
            if (_bits(tuyo) if v == "Buena" else int(tuyo)) != debe:
                return _cuento(t, i, v, _bits(tuyo) if v == "Buena" else tuyo, debe).replace("Ng ", "NgSeguidas ")
    return None
