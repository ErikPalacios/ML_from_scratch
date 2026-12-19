import datos

LLAVES = ["publicaciones", "videos", "sin_audio", "sin_hora", "rotados", "segundos"]


def prueba_llaves(ctx):
    """devuelve un diccionario con las 6 llaves"""
    resumir = ctx.funcion("resumen.py", "resumir")
    salio = resumir(ctx.datos / "subidas")
    ctx.cierto(isinstance(salio, dict), f"resumir debe devolver un dict; devolvió {type(salio).__name__}.")
    ctx.igual(sorted(salio), sorted(LLAVES), "Las llaves del diccionario")


def prueba_conteos(ctx):
    """cuenta publicaciones, videos, sin audio, sin hora y rotados"""
    resumir = ctx.funcion("resumen.py", "resumir")
    salio = resumir(ctx.datos / "subidas")
    esperado = datos.esperado(ctx.datos / "subidas")
    ctx.igual({k: salio[k] for k in LLAVES[:-1]}, {k: esperado[k] for k in LLAVES[:-1]}, "Los conteos")


def prueba_segundos(ctx):
    """suma los segundos de todos los videos (redondeado a 1 decimal)"""
    resumir = ctx.funcion("resumen.py", "resumir")
    salio = resumir(str(ctx.datos / "subidas"))
    esperado = datos.esperado(ctx.datos / "subidas")["segundos"]
    ctx.cierto(isinstance(salio["segundos"], float), "segundos debe ser un float.")
    ctx.cierto(abs(salio["segundos"] - esperado) < 0.05, f"segundos\n  salió: {salio['segundos']}\n  se esperaba: {esperado}")
