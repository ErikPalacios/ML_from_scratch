from entreno.prueba import lineas, sin_punto

import datos


def prueba_numero_dos(ctx):
    """imprime la ruta de todos los videos número 2, con guion bajo o con espacio"""
    salio = sorted(sin_punto(l) for l in lineas(ctx.bash("comando.sh")))
    esperado = datos.esperado(ctx.datos)
    con_espacio = [r for r in esperado if " " in r]
    if salio and not set(con_espacio) & set(salio) and set(salio) <= set(esperado):
        ctx.cierto(False, f"Salieron {len(salio)} de {len(esperado)}: faltan los que se llaman «video 2.mp4», con espacio.\n"
                          "  ¿Qué símbolo vale por «un carácter, el que sea»?")
    ctx.igual(salio, esperado, "Los videos número 2 (el orden no importa; aquí van ordenados)")
