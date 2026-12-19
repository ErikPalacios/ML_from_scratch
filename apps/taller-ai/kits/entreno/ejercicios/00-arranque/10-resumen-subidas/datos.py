"""subidas/ con un meta.json por publicación: lo que el teléfono dijo de cada video (segundos, hora de grabación,
rotación, si trae audio). Los videos son de relleno: aquí solo se lee meta.json."""

import json
import random
from pathlib import Path

from entreno import mundo


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    mundo.subidas(rng, carpeta / "subidas", n_publicaciones=rng.randint(10, 18), dias=4, tamanos=(2_000, 10_000))


def _metas(subidas: Path) -> list[dict]:
    return [json.loads(r.read_text(encoding="utf-8")) for r in sorted(subidas.rglob("meta.json"))]


def esperado(subidas: Path) -> dict:
    metas = _metas(subidas)
    videos = [v for m in metas for v in m["videos"]]
    return {
        "publicaciones": len(metas),
        "videos": len(videos),
        "sin_audio": sum(1 for v in videos if not v["audio"]),
        "sin_hora": sum(1 for v in videos if v["creado"] is None),
        "rotados": sum(1 for v in videos if v["rotacion"] != 0),
        "segundos": round(sum(v["segundos"] for v in videos), 1),
    }


def respuestas(semilla: int, carpeta: Path) -> dict:
    metas = sorted(_metas(carpeta / "subidas"), key=lambda m: m["publicacion_id"])
    primera = metas[0]
    return {
        "_vars": {"publicacion": primera["publicacion_id"]},
        "telefono": primera["telefono"],
        "sin_hora": sum(1 for v in primera["videos"] if v["creado"] is None),
    }
