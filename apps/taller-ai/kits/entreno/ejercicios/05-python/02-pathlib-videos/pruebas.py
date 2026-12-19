from pathlib import Path

import datos


def prueba_lista(ctx):
    """listar_videos(subidas) devuelve todos los videos, como texto y en orden"""
    listar_videos = ctx.funcion("videos.py", "listar_videos")
    subidas = ctx.datos / "subidas"
    salio = listar_videos(subidas)
    ctx.cierto(isinstance(salio, list), f"listar_videos debe devolver una lista; devolvió {type(salio).__name__}.")
    ctx.cierto(all(isinstance(r, str) for r in salio),
               "Cada elemento debe ser texto (str), no Path. Pista de forma: ruta.as_posix().")
    ctx.igual(salio, datos.esperado(subidas), "Los videos de subidas/ (relativos a subidas/, ordenados)")


def prueba_carpeta_como_texto(ctx):
    """también acepta la carpeta como texto"""
    listar_videos = ctx.funcion("videos.py", "listar_videos")
    subidas = ctx.datos / "subidas"
    ctx.igual(listar_videos(str(subidas)), datos.esperado(subidas), "listar_videos con la carpeta como str")


def prueba_carpeta_vacia(ctx):
    """una carpeta sin videos da una lista vacía"""
    listar_videos = ctx.funcion("videos.py", "listar_videos")
    vacia = ctx.datos / "vacia"
    vacia.mkdir(exist_ok=True)
    (vacia / "notas.txt").write_text("nada\n")
    ctx.igual(listar_videos(vacia), [], "listar_videos de una carpeta sin .mp4")
