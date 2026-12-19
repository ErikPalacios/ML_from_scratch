"""Este ejercicio se pasa contestando `uv run entreno inspeccionar 01`. Estas pruebas revisan los datos: que las
respuestas de datos.py sean las que dan ls y wc en tu máquina."""

import subprocess

from entreno.prueba import entorno_shell

import datos


def _lineas(ctx, comando: str) -> list[str]:
    salida = subprocess.run(["bash", "-c", comando], cwd=ctx.datos, capture_output=True, text=True,
                            env=entorno_shell()).stdout
    return [l for l in salida.splitlines() if l]


def prueba_respuestas(ctx):
    """las respuestas cuadran con ls y wc"""
    correctas = datos.respuestas(ctx.semilla, ctx.datos)
    donde = correctas["_vars"]
    elegida = f"subidas/{donde['dia_elegida']}/{donde['elegida']}"
    con_oculto = f"subidas/{donde['dia_oculto']}/{donde['con_oculto']}"
    ctx.igual(len(_lineas(ctx, "ls subidas")), correctas["dias"], "ls subidas")
    ctx.igual(len(_lineas(ctx, f"ls subidas/{donde['dia']}")), correctas["publicaciones_dia"], "ls de un día")
    ctx.igual(_lineas(ctx, f"ls -S {elegida}")[0], correctas["mas_pesado"], "ls -S: el más pesado")
    ctx.igual(_lineas(ctx, f"ls -t {elegida}")[0], correctas["mas_reciente"], "ls -t: el más reciente")
    ctx.igual(int(_lineas(ctx, f"wc -c < {elegida}/meta.json")[0]), correctas["bytes_meta"], "bytes de meta.json")
    ocultos = set(_lineas(ctx, f"ls -a {con_oculto}")) - set(_lineas(ctx, f"ls {con_oculto}")) - {".", ".."}
    ctx.igual(sorted(ocultos), [correctas["oculto"]], "ls -a: el archivo oculto")
