from entreno.prueba import lineas

import datos


def prueba_por_dia(ctx):
    """imprime archivo:conteo de requests con estado 504, una línea por log"""
    salio = [l.removeprefix("./") for l in lineas(ctx.bash("comando.sh"))]
    ctx.igual(salio, datos.esperado(ctx.datos), "Las requests con estado 504, por archivo")
