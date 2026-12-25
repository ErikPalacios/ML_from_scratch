# /// script
# requires-python = ">=3.12"
# dependencies = ["pymodbus==3.17.0"]
# ///
"""Los ocho casos de la celda, contra tu celda.st corriendo en el PLC de software y en tiempo real (unos dos minutos y medio).

    uv run prueba_plc.py          # todos
    uv run prueba_plc.py 3 4      # solo el tercero y el cuarto

La visión también es de mentiras: contesta lo que diga el caso, con el mismo trato de registros. Antes de cada caso se
reinicia el programa del PLC, y si el servicio de visión está corriendo se detiene."""
import subprocess
import sys
import time

from maquina import Cables, correr

OK, NG = 1, 2
CASOS = [
    ("buena, mala, buena", dict(piezas=[(100, OK), (700, NG), (1300, OK)]), {}, ["pasó", "apartada", "pasó"]),
    ("banda a 40 mm/s", dict(piezas=[(100, OK), (700, NG)], v=40), {}, ["pasó", "apartada"]),
    ("la segunda no tiene respuesta", dict(piezas=[(100, OK), (700, OK)]), dict(muda=(2,)), ["pasó", "apartada"]),
    ("la visión muere a medio golpe", dict(piezas=[(100, NG), (700, OK)], repone=(0.5, 12.4)), dict(muere=(7.25, 11.4)), ["apartada", "pasó"]),
    ("dos con 100 mm de hueco", dict(piezas=[(100, OK), (500, OK)], repone=(0.5, 9.4)), {}, ["pasó", "apartada"]),
    ("dos pegadas, sin hueco", dict(piezas=[(100, OK), (400, OK), (1300, OK)], repone=(0.5, 6.4, 9.4), vacia=8.4), {}, ["a mano", "a mano", "pasó"]),
    ("nadie oprime Reponer", dict(piezas=[(100, OK)], repone=(), segundos=5), {}, [None]),
    ("abren la puerta y la vacían", dict(piezas=[(100, OK), (700, OK)], puerta=(3.4, 6.4), vacia=5.4, repone=(0.5, 4.4, 7.4)), {}, ["a mano", "pasó"]),
]


class Vision:
    """Lo mínimo del otro lado: late, espera 370 mm de fotos y 0.32 s de cuentas, contesta con el número y espera el enterado."""
    def __init__(self, cables, piezas, muda=(), muere=None):
        self.k, self.piezas, self.muda, self.muere = cables, piezas, muda, muere
        self.latido, self.ultimo, self.pieza, self.listo, self.contesto = 0, 0.0, 0, None, False

    def __call__(self, t, movida, x, fin):
        if self.muere and self.muere[0] <= t < self.muere[1]:
            return
        w = lambda reg, *v: self.k.c.write_registers(reg, list(v))
        if t - self.ultimo > 0.2:
            self.latido, self.ultimo = self.latido + 1, t
            w(10, self.latido)
            if self.latido == 1:
                w(11, 1)
        pide, pieza, enterado = self.k.registros(0, 3)
        if pide and pieza != self.pieza:
            self.pieza, self.desde, self.listo, self.contesto = pieza, movida, None, False
            aqui = [k for k, f in enumerate(fin) if f is None and x[k] >= 0]
            self.cual = min(aqui, key=lambda k: x[k], default=0)
        if self.pieza and not self.contesto and movida - self.desde >= 370 and self.pieza not in self.muda:
            self.listo = self.listo or t + 0.32
            if t >= self.listo:
                w(12, self.pieza, self.piezas[self.cual][1])
                w(11, 3)
                self.contesto = True
        elif self.contesto and enterado:
            w(12, 0, 0)
            w(11, 1)


def en(*orden):
    subprocess.run(["docker", "exec", "dojo-planta", *orden], check=True, capture_output=True)


if __name__ == "__main__":
    en("bash", "-c", "systemctl stop vision-soldadura 2>/dev/null; systemctl reset-failed; true")
    elegidos = [int(a) - 1 for a in sys.argv[1:]] or range(len(CASOS))
    mal = 0
    for i in elegidos:
        nombre, caso, vision, espera = CASOS[i]
        en("carga.py", "reinicia")
        time.sleep(0.5)
        cables = Cables()
        assert cables.registros(0, 3) == [0, 0, 0], "el PLC no empezó de cero"
        cables.c.write_registers(10, [0, 0, 0, 0])
        fin, parada = correr(cables, cada_vuelta=Vision(cables, caso["piezas"], **vision), avisa=lambda *_: None, **{"segundos": 45, **caso})
        cables.c.close()
        bien = fin == espera
        mal += not bien
        print(f"{'bien' if bien else 'MAL '} {i + 1} {nombre:<32} {', '.join(f or 'no se movió' for f in fin)}   (banda parada {parada:.1f} s)", flush=True)
    print(f"{len(elegidos) - mal} de {len(elegidos)} casos pasaron")
    sys.exit(mal > 0)
