# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "pyyaml"]
# ///
"""La inspección: cámara → anillo → campo plano → detector → mapa por metro → rodillo culpable.
Este archivo se corre con el simulador, en una franja de 1,024 de los 8,192 píxeles. En planta, servicio.py usa el mismo ciclo sin fin."""
import argparse
import tempfile
import time

import numpy as np

from anillo import Anillo, hilo_camara
from correccion import MARGEN, NEGRO, Parejo, desparejo, leer_par, orillas, separar
from detector import Banco, manchas, rasgos
from fisica import CONFIG, cuadros_por_segundo, geometria, revisa_encoder
from mapa import Mapa
from rodillos import culpable
from simulador import CamaraSimulada, rollo_de_prueba

LINEAS, D = 512, CONFIG["detector"]
PIXEL, PASO = geometria()["pixel"], revisa_encoder()        # mm a lo ancho por píxel; mm a lo largo por pulso del encoder
BLOQUES_M = 1000 / (LINEAS * PASO)                          # bloques por metro


# region aprender
def aprender(blanca=None, buenas=None, metros=2.0, px=1024):
    """La puesta en marcha: placa blanca para el campo plano y unos metros de lámina buena para el banco.
    La lámina buena se pasa con la lámpara al 100, 90 y 85 %: así el detector conoce el grano que trae cuando envejece."""
    parejo = Parejo(blanca or CamaraSimulada(pixeles=px, semilla=1, blanco=True))
    buenas = buenas or [CamaraSimulada(pixeles=px, semilla=2 + i, luz_cansada=luz) for i, luz in enumerate(D["luces"])]
    unos, otros = [], []
    for buena in buenas:
        parejo.brillo = None
        for i in range(int(metros * 2 * BLOQUES_M)):
            claro, oscuro = leer_par(buena, LINEAS); izq, der = orillas(claro)
            if parejo.normal is None:
                parejo.normal = np.median(parejo(claro, oscuro, izq, der), (1, 2))      # así brilla la lámina buena el primer día
            r = rasgos(parejo(claro, oscuro, izq, der), D["celda_px"])
            (otros if i % 2 else unos).append(r.reshape(-1, r.shape[-1]))
    banco = Banco(np.concatenate(unos), D["banco"])
    banco.calibrar(np.concatenate(otros), D["margen"])                     # la otra mitad no la ha visto
    parejo.brillo = None
    return parejo, banco
# endregion


# region ciclo
def ciclo(camara, parejo, banco, cuenta, bloques=None, lugares=64, esperar=False):
    """El ciclo de producción. La cámara escribe en su propio hilo; aquí se lee, se corrige y se compara. Entrega un dato por bloque.
    Todo tramo que nadie vio sale en «ciegos»: lo peor que puede hacer un sistema así es perder lámina en silencio."""
    anillo = Anillo(lugares, LINEAS, camara.px); parejo.brillo = None
    hilo_camara(camara, anillo, bloques, esperar)
    esperado = desfase = 0                                                 # la línea que sigue, y los disparos que la cámara no atendió
    try:
        while (dato := anillo.tomar()) is not None:
            t, ciegos, m = time.perf_counter(), [], []
            bloque, linea = dato
            if linea > esperado:                                           # faltan bloques: los tiró el anillo o los perdió la red
                ciegos.append((esperado + desfase, linea + desfase, "bloque perdido"))
            esperado, desde = linea + LINEAS, linea + desfase
            claro, oscuro, bien = separar(bloque, desde)
            lados = orillas(np.maximum(claro, oscuro))
            if lados is None:
                ciegos.append((desde, desde + LINEAS, "no hay lámina"))
            else:
                if not bien[-1]:                                           # pares y nones cambiados: un disparo se quedó sin atender
                    desfase += 1; cuenta["disparos_perdidos"] += 1
                if not bien.any():                                         # venía al revés desde el principio: se endereza y se inspecciona
                    claro, oscuro, _ = separar(bloque, desde + 1)
                if bien.all() or not bien.any():
                    par = parejo(claro, oscuro, *lados)
                    m = manchas(par, banco.distancia(rasgos(par, D["celda_px"])), banco.umbral, D["celda_px"])
                    for k in ("col", "col0"):
                        for q in m:
                            q[k] += MARGEN if lados[0] else 0              # la distancia se cuenta desde la orilla de la lámina
                else:                                                      # se volteó a la mitad: ese bloque trae los dos campos revueltos
                    ciegos.append((desde, linea + desfase + LINEAS, "disparo perdido"))
            anillo.soltar()
            cuenta["bloques"] += 1; cuenta["segundos"] += time.perf_counter() - t; cuenta["perdidos"] = anillo.perdidos
            cuenta["tiles"] += camara.px // D["tile_px"] * (LINEAS // 2 // D["tile_px"])
            yield dict(desde=desde, hasta=linea + desfase + LINEAS, manchas=m, ciegos=ciegos)
        if anillo.fin > esperado:                                          # lo que se tiró al final
            yield dict(desde=anillo.fin + desfase, hasta=anillo.fin + desfase, manchas=[], ciegos=[(esperado + desfase, anillo.fin + desfase, "bloque perdido")])
        cuenta["perdidos"] = anillo.perdidos
        if anillo.error:
            raise anillo.error                                             # systemd ve que el programa cayó y lo levanta
    finally:
        anillo.cerrar()
# endregion


def cuenta_nueva():
    return dict(bloques=0, perdidos=0, disparos_perdidos=0, tiles=0, segundos=0.0)


def inspecciona(camara, parejo, banco, metros, lugares=64, esperar=True):
    """Unos metros de lámina, de principio a fin. esperar=True: el simulador va al paso de esta compu."""
    mapa, cuenta = Mapa(PASO, PIXEL), cuenta_nueva()
    for b in ciclo(camara, parejo, banco, cuenta, int(metros * BLOQUES_M), lugares, esperar):
        mapa.bloque(b)
    return mapa, cuenta


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--metros", type=float, default=12); a.add_argument("--salida", default=tempfile.mkdtemp())
    a = a.parse_args(); t0 = time.perf_counter(); parejo, banco = aprender()
    crudo, _ = leer_par(CamaraSimulada(semilla=5, blanco=True)); igual = (crudo - NEGRO) * parejo.ganancia[0]
    print(f"campo plano: la placa blanca cambiaba {desparejo(crudo - NEGRO):.1%} de orilla a orilla; ya corregida, {desparejo(igual):.1%}")
    print(f"banco: {len(banco.banco)} vectores de {banco.banco.shape[1]} números; umbral {banco.umbral:.2f} ({time.perf_counter() - t0:.1f} s en aprender)\n")
    # la cámara ve 12 mm de rodillo antes de la lámina, y la lámina camina 4 mm a cada lado
    reales = rollo_de_prueba(a.metros); mapa, cuenta = inspecciona(CamaraSimulada(reales, orilla=12, camina=4), parejo, banco, a.metros)
    print(" metro   orilla  tipo          puntos  claro  oscuro")
    for e in sorted(mapa.eventos, key=lambda e: e["y"]):
        print(f"{e['y'] / 1000:6.3f}  {e['x']:5.1f}   {e['tipo']:<12}  {e['puntos']:5.1f}   −{e['baja']:3.0%}   ×{e['sube']:.1f}")
    print("\n" + mapa.dibujo(a.metros, 1024 * PIXEL) + "\n")
    halla = [any(abs(e["y"] - d["y"]) < 12 and abs(e["x"] - d["x"]) < 12 for e in mapa.eventos) for d in reales]
    print(f"defectos puestos: {len(reales)}; encontrados: {sum(halla)}; eventos de más: {len(mapa.eventos) - sum(halla)}")
    for r in culpable(mapa.eventos, CONFIG["rodillos"]):
        print(f"marca repetida a {r['x']:.0f} mm de la orilla: {r['marcas']} veces, cada {r['periodo']:,.1f} mm → {r['rodillo'] or 'ningún rodillo de la lista'}")
        for nota, p, n, d in r["notas"]:
            print(f"    {n:<24} {np.pi * d:8,.1f} mm   nota {nota:.2f}")
    print(f"\n{cuenta['tiles']} cuadros a {cuenta['tiles'] / cuenta['segundos']:,.0f} por segundo en esta CPU; la línea completa pide {cuadros_por_segundo():,.0f}; "
          f"bloques perdidos: {cuenta['perdidos']}; metros sin ver: {mapa.metros_ciegos:.2f}")
    mapa.csv(f"{a.salida}/mapa.csv")
