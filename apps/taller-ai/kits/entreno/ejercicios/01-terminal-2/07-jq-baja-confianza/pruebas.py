from entreno.prueba import lineas

import datos


def prueba_top3(ctx):
    """imprime las 3 categorías con más predicciones de baja confianza, con su conteo"""
    salio = lineas(ctx.bash("comando.sh"))
    ctx.igual(salio, datos.esperado(ctx.datos), "conteo y categoría, de más a menos (3 líneas)")
