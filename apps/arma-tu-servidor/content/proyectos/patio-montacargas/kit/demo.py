# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.1", "scipy>=1.14"]
# ///
"""El cruce ciego, de punta a punta: cámaras simuladas, fusión, aviso, y un conductor que tarda en reaccionar y frena."""
import numpy as np

from aviso import Aviso
from fusion import Fusion, Pista
from geometria import CFG
from patio import PatioSimulado, cruce_peligroso, paseo_tranquilo

DT, CAD, X = 1 / CFG["camaras"]["cuadros"], CFG["cadena"], CFG["patio"]["cruce_x"]


# region corrida
def corrida(kmh=10, segundos=None, escena=cruce_peligroso, frena=True, **sensor):
    """Una pasada. Regresa cuándo avisó, dónde se detuvo la punta de las horquillas y qué tan bien se siguió a cada quien."""
    moviles, llegan = escena(kmh)
    patio = PatioSimulado(moviles, **sensor)
    fusion, aviso = Fusion(patio.cams, sensor.get("ruido_px")), Aviso(segundos)
    (carro, gente), avisos, error, mas, juntos = moviles, [], [], 1, []
    for k in range(int((llegan + 4) / DT)):
        t = k * DT
        pistas = fusion.paso(patio.leer(t), DT)
        antes, ahora = aviso.prendido, aviso.paso(pistas, DT)
        if ahora and not antes:
            avisos.append(t)
            if frena and carro.frena_en is None:                 # la luz tarda, y la persona al volante también
                carro.frena_en = t + CAD["latencia_s"] - DT + CAD["reaccion_s"]
        real, cerca = carro.en(t), lambda m: any(p.clase == m.clase and np.linalg.norm(p.x[:2] - m.en(t)) < 1 for p in pistas)
        if llegan - 4 < t < llegan:
            juntos.append(cerca(carro) and cerca(gente))         # ¿de verdad seguía viendo a los dos?
        if abs(real[0]) < 11:
            suyas = [p for p in pistas if p.clase == "montacargas"]
            mas = max(mas, len(suyas))
            if suyas:
                error.append(min(np.linalg.norm(p.x[:2] - real) for p in suyas))
    alto = X - carro.en(1e3)[0] - CFG["aviso"]["punta"] if carro.frena_en is not None else None
    llega_punta = llegan - CFG["aviso"]["punta"] / (kmh / 3.6)
    return dict(anticipo=llega_punta - avisos[0] if avisos else None, alto=alto, error=np.percentile(error, 95) if error else None, pistas=mas, avisos=len(avisos), juntos=np.mean(juntos))
# endregion


CASOS = [("Diseño: 4 cámaras, 6 m, PTP", {}), ("Una sola cámara", dict(camaras=1)), ("Postes de 3 m", dict(altura=3.0)),
         ("Relojes sueltos, 300 ms, 12 km/h", dict(desfase=0.3, kmh=12)), ("A 18 km/h", dict(kmh=18)), ("Aviso de 2 s", dict(segundos=2.0))]


def main():
    f = lambda x, u, d=1: "—" if x is None else f"{x:.{d}f} {u}"
    print(f"{'20 pasadas por caso':34}{'avisó en':>9}{'a la vista':>12}{'anticipo':>10}{'se detuvo a':>13}{'error 95 %':>12}{'montacargas':>13}")
    for nombre, op in CASOS:
        r = [corrida(semilla=s, **op) for s in range(20)]
        med = lambda k: (lambda v: float(np.median(v)) if v else None)([q[k] for q in r if q[k] is not None])
        print(f"{nombre:34}{sum(q['avisos'] > 0 for q in r):>6}/20{med('juntos'):>12.0%}{f(med('anticipo'), 's'):>10}{f(med('alto'), 'm'):>13}{f((med('error') or 0) * 100, 'cm', 0):>12}{med('pistas'):>13.0f}")
    print("\n«A la vista»: qué parte de los últimos 4 segundos siguió viendo a los dos.")
    print("«Se detuvo a»: metros entre la punta de las horquillas y el paso. Negativo: ya lo había invadido.\n")
    print("Avisos de más, con la persona en su pasillo a 3.5 m del carril (8 km/h, 40 pasadas):")
    for s in (3.5, 5.0, 8.0):
        falsos = sum(corrida(8, s, paseo_tranquilo, frena=False, semilla=k)["avisos"] > 0 for k in range(40))
        print(f"  avisar con {s:.1f} s  →  {falsos:2d} de 40")


if __name__ == "__main__":
    main()
