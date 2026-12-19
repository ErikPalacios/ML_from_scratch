"""recibido/: los archivos de una publicación, tal como llegaron por correo. Videos sueltos (alguno con espacio en
el nombre), dos fotos, el meta.json, un .DS_Store y una carpeta de borradores."""

import json
import random
from pathlib import Path

from entreno import mundo


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    recibido = carpeta / "recibido"
    cuantos = rng.randint(2, 4)
    con_espacio = set(rng.sample(range(1, cuantos + 1), rng.randint(1, cuantos - 1)))
    videos = [f"video {n}.mp4" if n in con_espacio else f"video_{n}.mp4" for n in range(1, cuantos + 1)]
    for nombre in videos:
        mundo.relleno(recibido / nombre, rng.randint(20_000, 120_000))
    mundo.relleno(recibido / "foto portada.jpg", rng.randint(3_000, 9_000))
    mundo.relleno(recibido / "miniatura.jpg", rng.randint(2_000, 5_000))
    meta = {"publicacion_id": mundo.id_publicacion(rng), "vendedor_id": mundo.id_vendedor(rng),
            "telefono": rng.choice(mundo.TELEFONOS), "videos": videos}
    (recibido / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (recibido / ".DS_Store").write_bytes(b"\0\0\0\1Bud1" + b"\0" * 200)
    for n in range(1, rng.randint(2, 4)):
        mundo.relleno(recibido / "borradores" / f"toma_{n}.mp4", rng.randint(5_000, 30_000))


def arbol(raiz: Path) -> dict[str, int]:
    """{ruta relativa: bytes} de todos los archivos (ocultos incluidos) debajo de `raiz`."""
    return {r.relative_to(raiz).as_posix(): r.stat().st_size for r in sorted(raiz.rglob("*")) if r.is_file()}


def videos(carpeta: Path) -> list[str]:
    return sorted(r.name for r in (carpeta / "recibido").glob("*.mp4"))
