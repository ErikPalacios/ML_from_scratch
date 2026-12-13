#!/usr/bin/env python3
"""Resume la captura de camara.py (estación 3) por segundo: cuántos cuadros salieron en cada segundo y sus ms medios. Lo usa
sostenido.sh para que 10 minutos de cámara (≈ 17,000 cuadros) quepan en ≈ 600 renglones. Corre en la Jetson. No se toca.

    python3 ~/dojo/memoria/por_segundo.py ~/dojo/memoria/registros/sostenido-m0-ven-camara.txt

Imprime «s,cuadros,inf_ms_media,total_ms_media»: s es el segundo desde el primer cuadro (la columna t de camara.py, el reloj
desde el primer cuadro cuando la fuente es la cámara). Un segundo sin cuadros sale con 0 (la pipeline se trabó: se ve).
Escrito para Python 3.6 (JetPack 4.6).
"""
import io
import sys


def por_segundo(texto):
    if "\n### cuadros\n" not in texto:
        return []
    filas = texto.split("\n### cuadros\n", 1)[1].split("\n### ", 1)[0].splitlines()[1:]
    cuenta, inf, total = {}, {}, {}
    for l in filas:
        p = l.split(",")
        if len(p) < 9:
            continue
        s = int(float(p[1]))
        cuenta[s] = cuenta.get(s, 0) + 1
        inf[s] = inf.get(s, 0.0) + float(p[6])
        total[s] = total.get(s, 0.0) + float(p[8])
    if not cuenta:
        return []
    out = []
    for s in range(0, max(cuenta) + 1):
        n = cuenta.get(s, 0)
        out.append("{},{},{},{}".format(s, n, "{:.2f}".format(inf[s] / n) if n else "", "{:.2f}".format(total[s] / n) if n else ""))
    return out


def main():
    if len(sys.argv) != 2:
        sys.exit("uso: python3 por_segundo.py <captura de camara.py>")
    with io.open(sys.argv[1], encoding="utf-8") as f:
        lineas = por_segundo(f.read())
    sys.stdout.write("\n".join(["s,cuadros,inf_ms_media,total_ms_media"] + lineas) + "\n")


if __name__ == "__main__":
    main()
