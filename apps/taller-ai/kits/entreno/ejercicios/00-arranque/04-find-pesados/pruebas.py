from entreno.prueba import lineas, sin_punto

import datos


def prueba_pesados(ctx):
    """imprime las rutas de los .mp4 de más de 500 KB, una por línea"""
    salida = ctx.bash("comando.sh")
    salio = sorted(sin_punto(l) for l in lineas(salida))
    ctx.igual(salio, datos.esperado(ctx.datos), "Los .mp4 de más de 500 KB (el orden no importa; aquí van ordenados)")


def prueba_solo_rutas(ctx):
    """no imprime nada más que las rutas"""
    salida = ctx.bash("comando.sh")
    extra = [l for l in lineas(salida) if not sin_punto(l).startswith("subidas/")]
    ctx.igual(extra, [], "Líneas que no son rutas de subidas/ (¿un encabezado, un conteo, un ls -l?)")
