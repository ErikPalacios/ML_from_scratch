"""Lo que inspecciona ver v0: un CSV de publicaciones (con nulos) y tres videos de producto de verdad, hechos con
ffmpeg: uno grabado de lado (rotación en los metadatos), uno sin audio y uno sin hora de grabación. Y un .txt, que
ver v0 todavía no sabe leer."""

import random
from pathlib import Path

from entreno import mundo


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    filas = mundo.publicaciones(rng, rng.randint(20, 60), multilinea=0, nulos=True)
    mundo.escribir_csv(filas, carpeta / "publicaciones.csv")
    hora = mundo.iso(mundo.LUNES.replace(hour=rng.randint(14, 23), minute=rng.randint(0, 59)))
    rotacion = rng.choice([90, -90])
    mundo.video(carpeta / "videos" / "rotado.mp4", rng.choice([2, 3]), 320, 180, fps=rng.choice([24, 30]),
                rotacion=rotacion, audio=True, creado=hora, texto="rotado")
    mundo.video(carpeta / "videos" / "mudo.mp4", rng.choice([2, 3]), 180, 320, fps=rng.choice([25, 30]),
                rotacion=0, audio=False, creado=hora, texto="mudo", color="blue")
    mundo.video(carpeta / "videos" / "sin_hora.mp4", rng.choice([2, 3, 4]), 320, 180, fps=rng.choice([30, 60]),
                rotacion=0, audio=True, creado=None, texto="sin hora", color="green")
    (carpeta / "notas.txt").write_text("ver v0 lee CSV y mp4; esto no.\n")


def respuestas(semilla: int, carpeta: Path) -> dict:
    import json
    import subprocess

    def probe(nombre):
        return json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(carpeta / "videos" / nombre)],
                                         capture_output=True, text=True, check=True).stdout)["streams"]
    rotacion = 0
    for lado in probe("rotado.mp4")[0].get("side_data_list", []):
        rotacion = int(lado.get("rotation", rotacion))
    return {"rotacion": rotacion, "streams_mudo": len(probe("mudo.mp4"))}
