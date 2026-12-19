import json
from pathlib import Path


def resumir(carpeta) -> dict:
    metas = [json.loads(ruta.read_text(encoding="utf-8")) for ruta in Path(carpeta).rglob("meta.json")]
    videos = [video for meta in metas for video in meta["videos"]]
    return {
        "publicaciones": len(metas),
        "videos": len(videos),
        "sin_audio": sum(1 for video in videos if not video["audio"]),
        "sin_hora": sum(1 for video in videos if video["creado"] is None),
        "rotados": sum(1 for video in videos if video["rotacion"] != 0),
        "segundos": float(round(sum(video["segundos"] for video in videos), 1)),
    }
