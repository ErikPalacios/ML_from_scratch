from pathlib import Path

from entreno.prueba import enteros, lineas

import datos

QUE = ["carpetas de día", "publicaciones", "videos (sin los ._ de macOS)", "videos de más de 500 KB",
       "archivos ocultos", "carpetas vacías", "KB que ocupa entrega/"]
_corridas: dict = {}


def _entrega_intacta(ctx) -> None:
    ctx.cierto(not (ctx.datos / "entrega-original").exists() and (ctx.datos / "entrega" / "LEEME.txt").exists(),
               f"Los datos de la semilla {ctx.semilla} ya están tocados: ¿corriste limpiar.sh ahí? "
               f"Rehazlos con: uv run entreno datos entrega --semilla {ctx.semilla} --rehacer")


def prueba_informe(ctx):
    """informe.sh imprime los siete números, en orden"""
    _entrega_intacta(ctx)
    salida = lineas(ctx.bash("informe.sh"))
    ctx.igual(len(salida), 7, "Cuántas líneas imprime informe.sh (un número por línea)")
    esperados = datos.numeros(ctx.datos)
    for puesto, (linea, esperado, que) in enumerate(zip(salida, esperados, QUE), 1):
        numeros = enteros(linea)
        ctx.cierto(bool(numeros) and linea.split()[0].isdigit(), f"La línea {puesto} ({que}) no empieza con un número: «{linea[:120]}»")
        ctx.igual(numeros[0], esperado, f"Línea {puesto}: {que}")


def prueba_informe_no_toca_nada(ctx):
    """informe.sh no cambia nada"""
    antes = datos.archivos(ctx.datos)
    ctx.bash("informe.sh")
    ctx.igual(datos.archivos(ctx.datos), antes, "Los archivos de la carpeta de datos después de correr informe.sh")


def _limpiar(ctx) -> Path:
    if "copia" not in _corridas:
        _entrega_intacta(ctx)
        copia = ctx.copia()
        ctx.bash("limpiar.sh", en=copia)
        _corridas["copia"] = copia
    return _corridas["copia"]


def prueba_copia_original(ctx):
    """limpiar.sh deja entrega-original/ igual a como llegó la entrega"""
    copia = _limpiar(ctx)
    ctx.cierto((copia / "entrega-original").is_dir(), "No existe entrega-original/.")
    ctx.igual(datos.archivos(copia / "entrega-original"), datos.archivos(ctx.datos / "entrega"),
              "Los archivos de entrega-original/ (todos, con la basura: es la copia de antes de limpiar)")
    ctx.igual(datos.carpetas(copia / "entrega-original"), datos.carpetas(ctx.datos / "entrega"),
              "Las carpetas de entrega-original/ (las vacías también se copian)")


def prueba_sin_basura(ctx):
    """en entrega/ no queda basura de macOS y todo lo demás sigue ahí"""
    copia = _limpiar(ctx)
    buenos, _ = datos.limpia(ctx.datos)
    ctx.igual(datos.archivos(copia / "entrega"), buenos, "Los archivos de entrega/ después de limpiar")


def prueba_sin_vacias(ctx):
    """en entrega/ no queda ninguna carpeta vacía"""
    copia = _limpiar(ctx)
    _, con_algo = datos.limpia(ctx.datos)
    quedaron = datos.carpetas(copia / "entrega")
    vacias = [c for c in quedaron if c not in con_algo]
    ctx.cierto(not vacias, "Quedaron carpetas vacías: " + ", ".join(vacias[:6]) +
               "\n  ¿Borraste las vacías antes que la basura? Una carpeta que solo tenía un .DS_Store se vacía al limpiarla.")
    ctx.igual(quedaron, con_algo, "Las carpetas de entrega/ después de limpiar")
