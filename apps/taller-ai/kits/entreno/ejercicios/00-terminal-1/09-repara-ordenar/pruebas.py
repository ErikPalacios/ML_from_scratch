from pathlib import Path

import datos

_corridas: dict = {}


def _correr(ctx) -> Path:
    """Corre tu script una vez, sobre una copia nueva de los datos, y devuelve esa copia."""
    if "copia" not in _corridas:
        ctx.cierto((ctx.datos / "recibido").is_dir(),
                   f"Los datos de la semilla {ctx.semilla} ya no tienen recibido/: ¿corriste tu script ahí? "
                   f"Rehazlos con: uv run entreno datos 09 --semilla {ctx.semilla} --rehacer")
        copia = ctx.copia()
        ctx.bash("ordenar.sh", en=copia)
        _corridas.update(copia=copia, errores=ctx.ultimo_stderr)
    return _corridas["copia"]


def prueba_sin_errores(ctx):
    """corre sin imprimir ningún error"""
    _correr(ctx)
    ctx.cierto(_corridas["errores"] == "", "Tu script todavía imprime errores. Arregla el primero y vuelve a correr:\n"
               + _corridas["errores"][:800])


def prueba_respaldo(ctx):
    """respaldo/ es una copia completa de recibido/ como estaba"""
    copia = _correr(ctx)
    ctx.cierto((copia / "respaldo").is_dir(), "No existe respaldo/.")
    ctx.igual(datos.arbol(copia / "respaldo"), datos.arbol(ctx.datos / "recibido"),
              "Los archivos de respaldo/ con sus bytes (deben ser los de recibido/ antes de tocar nada, ocultos y borradores incluidos)")


def prueba_publicacion(ctx):
    """publicacion/ tiene los videos, las fotos y el meta.json en su lugar"""
    copia = _correr(ctx)
    original = datos.arbol(ctx.datos / "recibido")
    esperado = {f"videos/{nombre}": original[nombre] for nombre in datos.videos(ctx.datos)}
    esperado.update({"fotos/foto portada.jpg": original["foto portada.jpg"], "fotos/miniatura.jpg": original["miniatura.jpg"],
                     "meta.json": original["meta.json"]})
    ctx.cierto((copia / "publicacion").is_dir(), "No existe publicacion/.")
    ctx.igual(datos.arbol(copia / "publicacion"), dict(sorted(esperado.items())), "Los archivos de publicacion/ con sus bytes")


def prueba_recibido_ya_no_esta(ctx):
    """recibido/ ya no existe"""
    copia = _correr(ctx)
    ctx.cierto(not (copia / "recibido").exists(), "recibido/ sigue ahí: algo quedó sin mover o sin borrar (míralo con ls -la).")
