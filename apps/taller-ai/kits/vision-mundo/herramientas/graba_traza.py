"""Graba laser/traza_celda.json: miles de vueltas de la celda con la solución. Solo lo usa quien mantiene la rama.

    python3 herramientas/graba_traza.py              # necesita numpy: uv run --with numpy python herramientas/graba_traza.py
    … --revisar                                      # no escribe: falla si la solución ya no hace lo grabado

Las entradas salen de una banda y una visión de mentiras, al azar pero siempre iguales. Lo que hace cada región se saca del
celda.st publicado, con leest.py; al final se comprueba que celda_sim.py hace exactamente lo mismo.
"""
import base64
import json
import random
import sys
import zlib
from pathlib import Path

VM = Path(__file__).resolve().parent.parent
ARMA = VM / "../../../arma-tu-servidor/content/proyectos/laser-soldadura/kit"
sys.dont_write_bytecode = True
sys.path[:0] = [str(VM / "laser"), str(ARMA.resolve())]
import numpy as np  # noqa: E402

import traza  # noqa: E402
from celda_sim import Celda  # noqa: E402
from leest import Programa, Vuelta  # noqa: E402

TOPE, VUELTAS, REGIONES = 2**32, 12000, ("latido", "pedir", "decidir", "empujar")


def grabar():
    texto = (ARMA / "plc" / "celda.st").read_text()
    partes, r = [Programa(texto, solo=x) for x in REGIONES], random.Random(7)
    v = partes[0].v
    for p in partes[1:]:                                 # las cuatro regiones comparten las mismas variables
        p.v = v
    azar = lambda p: r.random() < p
    filas, pulsos, latido, callada, res, vistas = [], TOPE - 4000, 0, 0, (1, 0, 0), 0
    tapa, hueco, toca, plan, reponer, puerta, avance = 0, 300, 0, None, 0, 0, 0
    otro, distraido = random.Random(8), 0                # aparte, para no mover lo demás de la grabación
    for i in range(VUELTAS):
        marcha = v["MarchaBanda"]
        paso = 40 if marcha else 0
        pulsos = (pulsos + paso) % TOPE
        # la fila de piezas: 300 mm de pieza y un hueco que cambia; a veces, dos pegadas
        if marcha:
            if tapa > 0:
                tapa -= paso
                if tapa <= 0:
                    hueco = r.choice([1000, 3500, 4000, 5000, 7000, 9000]) if not azar(0.04) else 40
            else:
                hueco -= paso
                if hueco <= 0:
                    tapa = 3000 if not azar(0.04) else 6200        # 6200: dos sin hueco entre ellas
        elif v["Vaciar"] and azar(0.02):
            tapa, hueco = 0, 2000                                  # el operador vacía la celda
        # la visión
        callada = max(callada - 1, 0) or (r.randint(90, 160) if azar(0.0015) else 0)
        if not callada and i % 5 == 0:
            latido = (latido + 1) % 65536
        if v["Pide"] == 1 and v["Pieza"] != vistas:
            vistas, toca = v["Pieza"], i + r.randint(60, 110)
            plan = r.choice(["ok"] * 5 + ["ng", "ng", "tres", "vieja", "vieja", "muda", "tarde"])
            if vistas % 9 in (5, 6, 7):                             # de vez en cuando, tres malas seguidas
                plan = "ng"
            if vistas == 1:                                         # nadie contesta la primera, y el contador da la vuelta esperando
                plan = "muda"
            if plan == "tarde":
                toca = i + 145
        if plan == "vieja" and v["Pide"] and i > toca - 50:         # el resultado de la pieza anterior, y era bueno
            res = (3, (vistas - 1) % 65536, 1)
        if plan and plan != "muda" and i >= toca and not callada:
            res, plan = (3, vistas, {"ok": 1, "vieja": r.choice([1, 2]), "tarde": 1, "ng": 2, "tres": 3}[plan]), None
        elif plan is None and v["Enterado"] == 1 and azar(0.5):
            res = (1, 0, 0) if azar(0.8) else (1, res[1], res[2])
        if plan == "muda":
            res = (2, 0, 0)
        # las personas
        if v["Muerta"] and not reponer and azar(0.03):
            reponer = r.choice([3, 30, 200])
        reponer = max(reponer - 1, 0)
        puerta = max(puerta - 1, 0) or (r.randint(20, 80) if azar(0.0008) else 0)
        avance = max(avance - 1, 0) or (r.randint(5, 40) if v["Muerta"] and azar(0.004) else 0)
        distraido = max(distraido - 1, 0) or (3 if otro.random() < 0.003 else 0)      # Avance con la banda andando: no debe pasar nada
        e = dict(Fotocelda=tapa > 0, PulsosBanda=Vuelta(pulsos), Latido=latido, Estado=0 if azar(0.0005) else res[0], ResPieza=res[1],
                 Resultado=res[2], Reponer=reponer > 0, SeguridadOk=puerta == 0, Avance=avance > 0 or (distraido > 0 and not v["Muerta"]))
        fila = [int(x) for x in e.values()]
        fila = [fila[0], fila[1], *fila[2:]]
        for p, nombre in zip(partes, REGIONES):
            p.ciclo(**e)
            fila += [traza._bits(v["Buena"]) if x == "Buena" else int(v[traza.EN_ST.get(x, x)]) for x in traza.VARIABLES]
        filas.append(fila + [int(v["Empuja"]), int(v["MarchaBanda"])])
    return np.array(filas, np.int64).T


if __name__ == "__main__":
    t = grabar()
    cambios = np.diff(t, axis=1, prepend=0).astype(np.uint32)
    texto = json.dumps({"nota": "La genera herramientas/graba_traza.py con la solución. Se lee con traza.py.", "vueltas": t.shape[1],
                        "datos": base64.b64encode(zlib.compress(cambios.astype("<u4").tobytes(), 9)).decode()}) + "\n"
    ruta = VM / "laser" / "traza_celda.json"
    if "--revisar" in sys.argv:
        viejo = traza.leer()
        if any(viejo[c] != t[k].tolist() for k, c in enumerate(traza.COLUMNAS)):
            raise SystemExit("✗ la grabación ya no es lo que hace la solución. Si el cambio es a propósito: graba_traza.py")
    else:
        ruta.write_text(texto)
    mal = traza.contra_celda(Celda)
    if mal:
        raise SystemExit(f"✗ celda_sim.py y celda.st no hacen lo mismo. {mal}")
    d = dict(zip(traza.COLUMNAS, t))
    pide, pidio = d["final Pide"], d["pedir Pide"]
    print(f"✓ {t.shape[1]} vueltas, {d['final Pieza'][-1]} piezas pedidas, {len(texto) // 1024} KB. "
          f"Respuestas con número ajeno: {int(((d['estado'] == 3) & (pidio == 1) & (d['res_pieza'] != d['pedir Pieza'])).sum())} vueltas; "
          f"SIN MEDIDA: {int(((pidio == 1) & (pide == 0) & (d['resultado'] == 3)).sum())}; "
          f"tres malas seguidas: {int((np.diff(d['final Ng']) > 0)[d['final Ng'][1:] == 3].sum())}; "
          f"el contador dio la vuelta {int((np.diff(d['pulsos']) < 0).sum())} vez")
