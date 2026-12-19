import os
from pathlib import Path

import datos


def prueba_ruta_absoluta(ctx):
    """cuenta bien con la ruta completa (como en el servidor)"""
    videos_por_publicacion = ctx.funcion("por_publicacion.py", "videos_por_publicacion")
    subidas = (ctx.datos / "subidas").resolve()
    ctx.igual(videos_por_publicacion(subidas), datos.esperado(subidas),
              f"videos_por_publicacion({subidas}) · publicación → videos")


def prueba_ruta_relativa(ctx):
    """y con la ruta relativa (como en la laptop)"""
    videos_por_publicacion = ctx.funcion("por_publicacion.py", "videos_por_publicacion")
    antes = Path.cwd()
    os.chdir(ctx.datos)
    try:
        salio = videos_por_publicacion(Path("subidas"))
    finally:
        os.chdir(antes)
    ctx.igual(salio, datos.esperado(ctx.datos / "subidas"), "videos_por_publicacion(Path('subidas'))")
