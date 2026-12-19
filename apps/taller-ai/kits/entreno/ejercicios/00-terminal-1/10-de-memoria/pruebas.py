from entreno.prueba import enteros, lineas, sin_punto

import datos


def _linea(ctx, numero: int) -> str:
    comandos = ctx.comandos("comandos.sh")
    ctx.igual(len(comandos), 6, "Cuántas líneas con comandos tiene comandos.sh (una por consigna; las vacías y las que empiezan con # no cuentan)")
    return ctx.linea(comandos[numero - 1])


def _rutas(salida: str) -> list[str]:
    return sorted(sin_punto(l).rstrip("/") for l in lineas(salida))


def prueba_1_primeras(ctx):
    """1 · las 4 primeras líneas de publicaciones.csv"""
    salio = [l for l in _linea(ctx, 1).splitlines() if l.strip()]
    ctx.igual(salio, datos.esperado(ctx.datos)["primeras"], "Consigna 1: las 4 primeras líneas de publicaciones.csv")


def prueba_2_cuantas(ctx):
    """2 · cuántas líneas tiene el log del lunes"""
    numeros = enteros(_linea(ctx, 2))
    ctx.cierto(bool(numeros), "Consigna 2: no salió ningún número.")
    ctx.igual(numeros[0], datos.esperado(ctx.datos)["lineas"], "Consigna 2: cuántas líneas tiene logs/predicciones-2026-11-02.jsonl")


def prueba_3_metas(ctx):
    """3 · todos los meta.json de subidas/"""
    ctx.igual(_rutas(_linea(ctx, 3)), datos.esperado(ctx.datos)["metas"], "Consigna 3: la ruta de todos los meta.json (ordenadas)")


def prueba_4_dias(ctx):
    """4 · solo las carpetas de día"""
    salio = sorted(ruta.split("/")[-1] for ruta in _rutas(_linea(ctx, 4)))
    esperado = datos.esperado(ctx.datos)["dias"]
    if "subidas" in salio:
        ctx.cierto(False, "Consigna 4: también salió «subidas». find imprime la carpeta de donde parte: "
                          "pídele que empiece un nivel abajo (-mindepth 1), o usa un comodín.")
    ctx.igual(salio, esperado, "Consigna 4: las carpetas de día (solo su nombre, ordenadas)")


def prueba_5_kb(ctx):
    """5 · cuántos KB ocupa subidas/"""
    salida = lineas(_linea(ctx, 5))
    ctx.igual(len(salida), 1, "Consigna 5: cuántas líneas salieron (se pide un solo total)")
    numeros = enteros(salida[0])
    ctx.cierto(bool(numeros) and salida[0].split()[0].isdigit(), f"Consigna 5: se esperaba un número entero de KB al principio. Salió: «{salida[0][:120]}»")
    ctx.igual(numeros[0], datos.esperado(ctx.datos)["kb"], "Consigna 5: KB que ocupa subidas/ (según el du de tu máquina)")


def prueba_6_pesados(ctx):
    """6 · los .mp4 de más de 500 KB"""
    ctx.igual(_rutas(_linea(ctx, 6)), datos.esperado(ctx.datos)["pesados"], "Consigna 6: los .mp4 de más de 500 KB (ordenados)")
