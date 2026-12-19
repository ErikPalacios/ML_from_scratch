from entreno.prueba import enteros, lineas

import datos


def prueba_conteo(ctx):
    """imprime cuántos videos hay en subidas/, en minúsculas o en mayúsculas"""
    salida = lineas(ctx.bash("comando.sh"))
    ctx.cierto(bool(salida), "No imprimió nada.")
    numeros = enteros(salida[-1])
    ctx.cierto(bool(numeros), f"La última línea no trae un número: «{salida[-1]}»")
    esperado = datos.esperado(ctx.datos)
    if numeros[0] == datos.solo_minusculas(ctx.datos) != esperado:
        ctx.cierto(False, f"Va el primero: ya no depende de dónde estás parado. Pero salieron {numeros[0]} y son {esperado}:\n"
                          "  faltan los que terminan en .MP4, en mayúsculas.")
    ctx.igual(numeros[0], esperado, "Cuántos videos hay en subidas/ (el primer número de la última línea)")
