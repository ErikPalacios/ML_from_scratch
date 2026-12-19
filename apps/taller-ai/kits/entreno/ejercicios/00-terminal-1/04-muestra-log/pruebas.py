from entreno.prueba import enteros

import datos


def _salida(ctx) -> list[str]:
    return [l.strip() for l in ctx.bash("comando.sh").splitlines() if l.strip()]


def prueba_cinco_lineas(ctx):
    """imprime cinco líneas y nada más"""
    salio = _salida(ctx)
    ctx.igual(len(salio), 5, "Cuántas líneas imprimió (la primera del log, las tres últimas y el conteo)")


def prueba_primera(ctx):
    """la línea 1 es la primera del log del lunes"""
    ctx.igual(_salida(ctx)[0], datos.esperado(ctx.datos)["primera"], "La primera línea")


def prueba_ultimas(ctx):
    """las líneas 2 a 4 son las tres últimas del log"""
    ctx.igual(_salida(ctx)[1:4], datos.esperado(ctx.datos)["ultimas"], "Las tres últimas líneas, en el orden del archivo")


def prueba_conteo(ctx):
    """la línea 5 trae cuántas líneas tiene el log"""
    ultima = _salida(ctx)[4]
    numeros = enteros(ultima)
    ctx.cierto(bool(numeros), f"La quinta línea no trae un número: «{ultima[:120]}»")
    ctx.igual(numeros[0], datos.esperado(ctx.datos)["cuantas"], "Cuántas líneas tiene el log del lunes")
