from entreno.prueba import enteros, lineas

import datos


def prueba_total(ctx):
    """imprime el total de bytes de todos los .mp4"""
    salida = lineas(ctx.bash("comando.sh"))
    ctx.cierto(bool(salida), "No imprimió nada.")
    numeros = enteros(salida[-1])
    ctx.cierto(bool(numeros), f"La última línea no trae un número: «{salida[-1]}»")
    ctx.igual(numeros[0], datos.esperado(ctx.datos), "El total de bytes (el primer número de la última línea)")
