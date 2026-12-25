"""Ocho situaciones de la celda, con lo que debe pasar en cada una, contra lo que hace tu `Celda`. Lo trae el kit.

    uv run correr.py casos                   # los ocho
    uv run correr.py casos --cuenta 5        # el quinto, contado paso a paso

Y un caso tuyo. De cada pieza: a cuántos mm de la fotocelda empieza, y qué contesta la visión:

    uv run correr.py casos --piezas "100 pasa, 700 no pasa, 1300 pasa"
    uv run correr.py casos --piezas "100 pasa, 700 callada" --velocidad 80 --reponer 0.1,12
"""
import argparse

import celda_sim
from celda_sim import CASOS, DT, correr

DEBE = [("pasó", "apartada", "pasó"), ("pasó", "apartada"), ("pasó", "apartada"), ("apartada", "pasó"), ("pasó", "apartada"),
        ("a mano", "a mano", "pasó"), ("no se movió",), ("a mano", "pasó")]
CODIGO = {"pasa": 1, "no pasa": 2, "sin medida": 3, "callada": 1}


class Contada(celda_sim.Celda):
    """Tu Celda, y además anota cuándo cambia algo que se ve desde afuera."""
    relato, vuelta, vistas = None, 0, None

    def ciclo(s, fotocelda, pulsos, latido, estado, res_pieza, resultado, **k):
        super().ciclo(fotocelda, pulsos, latido, estado, res_pieza, resultado, **k)
        s.vuelta += 1
        ve = {"foto": fotocelda, "Pide": s.Pide, "Empuja": s.Empuja, "MarchaBanda": s.MarchaBanda, "Ng": s.Ng}
        antes, s.vistas = s.vistas or dict.fromkeys(ve, 0), ve
        dice = lambda x: Contada.relato.append(f"{s.vuelta * DT:6.2f} s   {x}")
        if ve["MarchaBanda"] != antes["MarchaBanda"]:
            dice("la banda arranca" if ve["MarchaBanda"] else "la banda SE DETIENE")
        if ve["foto"] and not antes["foto"]:
            dice("una pieza tapa la fotocelda" + (f": pide medir la {s.Pieza}" if ve["Pide"] and not antes["Pide"] else ""))
        if antes["Pide"] and not ve["Pide"]:
            dice(f"cierra la {s.Pieza}: " + ({1: "llegó un OK", 2: "llegó un NG", 3: "llegó un SIN MEDIDA"}[resultado] if estado == 3 and res_pieza == s.Pieza else "se acabó el plazo y nadie contestó")
                 + (f". Malas seguidas: {s.Ng}" if s.Ng else ""))
        if ve["Empuja"] and not antes["Empuja"]:
            dice("el empujador sale")


def con_cuento(caso):
    Contada.relato = []
    sana, celda_sim.Celda = celda_sim.Celda, Contada
    try:
        fin, parada, _ = correr(**caso)
    finally:
        celda_sim.Celda = sana
    print("\n".join(Contada.relato) or "  no pasó nada")
    print("\nal final: " + ", ".join(f"la {i} {'se quitó a mano' if f == 'a mano' else f or 'no llegó al final'}" for i, f in enumerate(fin, 1)) + f". Banda parada: {parada:.1f} s")


def piezas_de(texto):
    van, muda = [], []
    for i, x in enumerate((x.strip() for x in texto.split(",")), 1):
        mm, _, que = x.partition(" ")
        if not mm.replace(".", "", 1).isdigit() or que.strip() not in CODIGO:
            raise argparse.ArgumentTypeError(f"no entiendo «{x}». Va así: \"100 pasa, 700 no pasa, 1300 sin medida, 1900 callada\"")
        van.append((float(mm), CODIGO[que.strip()]))
        muda += [i] if que.strip() == "callada" else []
    if any(b[0] <= a[0] for a, b in zip(van, van[1:])):
        raise argparse.ArgumentTypeError("los mm van de menor a mayor: la primera es la que llega antes")
    return van, tuple(muda)


if __name__ == "__main__":
    a = argparse.ArgumentParser(prog="uv run correr.py casos", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--cuenta", type=int, choices=range(1, 9), help="cuenta ese caso paso a paso")
    a.add_argument("--piezas", type=piezas_de, help="un caso tuyo")
    a.add_argument("--velocidad", type=float, default=100.0, help="mm/s")
    a.add_argument("--reponer", default="0.1", help="en qué segundos el operador oprime Reponer")
    a = a.parse_args()
    if a.piezas:
        van, muda = a.piezas
        con_cuento(dict(piezas=van, muda=muda, v=a.velocidad, repone=tuple(float(x) for x in a.reponer.split(",")), segundos=(van[-1][0] + 1100) / a.velocidad + 15))
    elif a.cuenta:
        print(f"{a.cuenta}. {CASOS[a.cuenta - 1][0]}\n")
        con_cuento(CASOS[a.cuenta - 1][1])
    else:
        print(f"{'':<34}{'lo que debe pasar':<28}tu Celda")
        falta = None
        for i, ((nombre, caso), debe) in enumerate(zip(CASOS, DEBE), 1):
            try:
                fin = tuple(f or "no se movió" for f in correr(**caso)[0])
                tuya = "igual" if fin == debe else ", ".join(fin) + "   ← distinto"
            except NotImplementedError as e:
                falta, tuya = str(e), "todavía no"
            print(f"{i}. {nombre:<31}{', '.join(debe):<28}{tuya}")
        if falta:
            print(f"\nLa columna de la derecha se llena en el paso 6: {falta}")
