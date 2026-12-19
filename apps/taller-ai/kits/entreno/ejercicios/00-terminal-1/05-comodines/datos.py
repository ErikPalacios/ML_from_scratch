"""subidas/ con videos de relleno. Algunos «video_2.mp4» y «video_3.mp4» llegan renombrados con espacio
(«video 2.mp4»), como los deja quien los renombra en su teléfono."""

import json
import random
from pathlib import Path

from entreno import mundo


def _renombrar(video: Path) -> None:
    nuevo = video.with_name(video.name.replace("_", " "))
    video.rename(nuevo)
    meta = video.parent / "meta.json"
    datos_meta = json.loads(meta.read_text(encoding="utf-8"))
    for item in datos_meta["videos"]:
        if item["archivo"] == video.name:
            item["archivo"] = nuevo.name
    meta.write_text(json.dumps(datos_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    subidas = carpeta / "subidas"
    while True:  # hacen falta al menos 3 publicaciones con segundo video
        mundo.subidas(rng, subidas, n_publicaciones=rng.randint(10, 16), dias=rng.randint(3, 4), tamanos=(4_000, 20_000))
        segundos = sorted(subidas.glob("*/*/video_2.mp4"))
        if len(segundos) >= 3:
            break
        for hijo in sorted(subidas.rglob("*"), reverse=True):
            hijo.rmdir() if hijo.is_dir() else hijo.unlink()
    rng.shuffle(segundos)
    for video in segundos[:rng.randint(1, len(segundos) - 2)]:  # siempre queda alguno con guion bajo
        _renombrar(video)
    terceros = sorted(subidas.glob("*/*/video_3.mp4"))
    if terceros:
        _renombrar(rng.choice(terceros))


def esperado(carpeta: Path) -> list[str]:
    return sorted(r.relative_to(carpeta).as_posix() for r in (carpeta / "subidas").glob("*/*/video?2.mp4"))


def respuestas(semilla: int, carpeta: Path) -> dict:
    subidas = carpeta / "subidas"
    return {
        "publicaciones": sum(1 for p in subidas.glob("*/*") if p.is_dir()),
        "con_espacio": sum(1 for r in subidas.glob("*/*/*.mp4") if " " in r.name),
    }
