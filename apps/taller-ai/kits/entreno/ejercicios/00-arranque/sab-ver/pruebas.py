"""Las pruebas del reto `ver` v0. Tu código va en ver/ver.py (en la raíz del kit), no en esta carpeta."""

import json
import math
import subprocess
import sys

import pandas as pd

ARCHIVO = "ver.py"


def _ffprobe(ruta):
    salida = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(ruta)],
                            capture_output=True, text=True, check=True).stdout
    return json.loads(salida)


def _esperado_video(ruta) -> dict:
    info = _ffprobe(ruta)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    numerador, denominador = video["r_frame_rate"].split("/")
    rotacion = 0
    for lado in video.get("side_data_list", []):
        if "rotation" in lado:
            rotacion = int(lado["rotation"])
    return {
        "tipo": "video",
        "duracion_s": float(info["format"]["duration"]),
        "streams": [{"tipo": s["codec_type"], "codec": s["codec_name"]} for s in info["streams"]],
        "ancho": int(video["width"]),
        "alto": int(video["height"]),
        "fps": int(numerador) / int(denominador),
        "rotacion": rotacion,
        "audio": any(s["codec_type"] == "audio" for s in info["streams"]),
        "creado": info["format"].get("tags", {}).get("creation_time"),
    }


def prueba_csv(ctx):
    """describir(CSV): filas, columnas, dtypes, nulos y head"""
    describir = ctx.funcion(ARCHIVO, "describir")
    ruta = ctx.datos / "publicaciones.csv"
    tabla = pd.read_csv(ruta)
    salio = describir(ruta)
    ctx.cierto(isinstance(salio, dict), f"describir debe devolver un dict; devolvió {type(salio).__name__}.")
    ctx.igual(salio.get("tipo"), "csv", "tipo")
    ctx.igual(salio.get("filas"), len(tabla), "filas (sin el encabezado)")
    ctx.igual(salio.get("columnas"), list(tabla.columns), "columnas, en orden")
    ctx.igual(salio.get("dtypes"), {c: str(t) for c, t in tabla.dtypes.items()}, "dtypes como texto (str(dtype) de pandas)")
    ctx.igual(salio.get("nulos"), {c: int(n) for c, n in tabla.isna().sum().items()}, "nulos por columna")
    cabeza = salio.get("head")
    ctx.cierto(isinstance(cabeza, list) and all(isinstance(f, dict) for f in cabeza),
               "head debe ser una lista de diccionarios (una fila = un dict).")
    ctx.igual([f.get("publicacion_id") for f in cabeza], list(tabla["publicacion_id"].head(5)), "publicacion_id de las filas de head (las primeras 5)")


def prueba_videos(ctx):
    """describir(mp4): duración, streams, tamaño, fps, rotación, audio y hora de grabación"""
    describir = ctx.funcion(ARCHIVO, "describir")
    for nombre in ("rotado.mp4", "mudo.mp4", "sin_hora.mp4"):
        ruta = ctx.datos / "videos" / nombre
        esperado = _esperado_video(ruta)
        salio = describir(ruta)
        ctx.cierto(isinstance(salio, dict), f"describir({nombre}) debe devolver un dict.")
        ctx.cierto(math.isclose(float(salio.get("duracion_s", -1)), esperado["duracion_s"], abs_tol=0.1),
                   f"{nombre}: duracion_s\n  salió: {salio.get('duracion_s')}\n  se esperaba: {esperado['duracion_s']} (±0.1)")
        ctx.cierto(math.isclose(float(salio.get("fps", -1)), esperado["fps"], abs_tol=0.01),
                   f"{nombre}: fps\n  salió: {salio.get('fps')}\n  se esperaba: {esperado['fps']}")
        for llave in ("tipo", "streams", "ancho", "alto", "rotacion", "audio", "creado"):
            ctx.igual(salio.get(llave), esperado[llave], f"{nombre}: {llave}")


def prueba_lo_que_trae_cada_video(ctx):
    """el rotado trae rotación, el mudo no trae audio y sin_hora no trae hora"""
    describir = ctx.funcion(ARCHIVO, "describir")
    ctx.cierto(describir(ctx.datos / "videos" / "rotado.mp4")["rotacion"] in (90, -90), "rotado.mp4 debe tener rotación ±90.")
    ctx.igual(describir(ctx.datos / "videos" / "mudo.mp4")["audio"], False, "mudo.mp4: audio")
    ctx.igual(describir(ctx.datos / "videos" / "sin_hora.mp4")["creado"], None, "sin_hora.mp4: creado")


def prueba_terminal(ctx):
    """python ver/ver.py <archivo> imprime algo legible, y falla claro con lo que no sabe leer"""
    ruta = ctx.archivo(ARCHIVO)
    tabla = pd.read_csv(ctx.datos / "publicaciones.csv")
    csv = subprocess.run([sys.executable, str(ruta), str(ctx.datos / "publicaciones.csv")], capture_output=True, text=True, timeout=60)
    ctx.igual(csv.returncode, 0, f"código de salida con el CSV (stderr: {csv.stderr.strip()[-300:]})")
    ctx.cierto(str(len(tabla)) in csv.stdout, f"Lo que imprime con el CSV debe decir cuántas filas tiene ({len(tabla)}).")
    video = subprocess.run([sys.executable, str(ruta), str(ctx.datos / "videos" / "rotado.mp4")], capture_output=True, text=True, timeout=60)
    ctx.igual(video.returncode, 0, f"código de salida con un mp4 (stderr: {video.stderr.strip()[-300:]})")
    ctx.cierto("rot" in video.stdout.lower(), "Lo que imprime con un mp4 debe mencionar la rotación.")
    txt = subprocess.run([sys.executable, str(ruta), str(ctx.datos / "notas.txt")], capture_output=True, text=True, timeout=60)
    ctx.cierto(txt.returncode != 0, "Con un .txt (que ver v0 no sabe leer) debe terminar con código distinto de 0.")
    ctx.cierto((txt.stdout + txt.stderr).strip() != "" and "Traceback" not in txt.stderr,
               "Con un .txt debe decir que no sabe leerlo, sin un traceback.")
