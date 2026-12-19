import re

from entreno.prueba import lineas, sin_punto

import datos


def prueba_por_dia(ctx):
    """imprime los KB que ocupa cada carpeta de día, una línea por día"""
    salio = []
    for linea in lineas(ctx.bash("comando.sh")):
        partes = linea.split(" ", 1)
        ctx.cierto(len(partes) == 2 and re.fullmatch(r"\d+", partes[0]) is not None,
                   f"Cada línea va como «KB ruta», con los KB en número entero. Salió: «{linea[:120]}»\n"
                   "  ¿Usaste -h? Aquí van en KB: -k.")
        salio.append((int(partes[0]), sin_punto(partes[1]).rstrip("/")))
    ctx.igual(sorted(salio, key=lambda par: par[1]), datos.esperado(ctx.datos),
              "KB por carpeta de día (ordenado por nombre; el orden no importa)")
