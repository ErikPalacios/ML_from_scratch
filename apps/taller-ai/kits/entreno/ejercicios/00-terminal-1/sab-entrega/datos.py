"""entrega/: lo que manda el equipo de la app sin haberlo revisado. subidas/ con videos de relleno (unos en .MP4,
unos con espacio), basura de macOS (.DS_Store y ._algo), dos publicaciones vacías y una que solo trae basura;
logs/ del clasificador y un LEEME.txt."""

import random
import subprocess
from pathlib import Path

from entreno import mundo

LIMITE_KB = 500


def _es_basura(ruta: Path) -> bool:
    return ruta.name == ".DS_Store" or ruta.name.startswith("._")


def _es_video(ruta: Path) -> bool:
    return ruta.is_file() and ruta.suffix.lower() == ".mp4" and not ruta.name.startswith("._")


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    entrega = carpeta / "entrega"
    subidas = entrega / "subidas"
    mundo.subidas(rng, subidas, n_publicaciones=rng.randint(10, 14), dias=rng.randint(3, 4), con_espacios=2,
                  basura_mac=rng.randint(2, 3), mayusculas=2, tamanos=(100_000, 1_000_000))
    for ruta in subidas.rglob("*"):  # lejos de la orilla de los 500 KB
        if _es_video(ruta) and abs(ruta.stat().st_size - LIMITE_KB * 1024) < 4096:
            mundo.relleno(ruta, LIMITE_KB * 1024 + 8192)
    dias = sorted(d for d in subidas.iterdir() if d.is_dir())
    usados = {p.name for p in subidas.glob("*/*")}

    def nueva() -> Path:
        while True:
            publicacion = mundo.id_publicacion(rng)
            if publicacion not in usados:
                usados.add(publicacion)
                return rng.choice(dias) / publicacion

    for _ in range(2):  # subidas a medias: la carpeta se creó y no llegó nada
        nueva().mkdir()
    solo_basura = nueva()
    solo_basura.mkdir()
    (solo_basura / ".DS_Store").write_bytes(b"\0\0\0\1Bud1" + b"\0" * 200)
    mundo.logs(rng, entrega / "logs", dias=rng.randint(2, 3), por_dia=rng.randint(80, 160))
    (entrega / "LEEME.txt").write_text("Entrega del equipo de la app: las subidas de la semana y los logs del clasificador.\n",
                                       encoding="utf-8")


def numeros(carpeta: Path) -> list[int]:
    """Los siete números del informe, en orden."""
    entrega = carpeta / "entrega"
    subidas = entrega / "subidas"
    todo = list(entrega.rglob("*"))
    videos = [r for r in todo if _es_video(r)]
    kb = subprocess.run(["du", "-sk", "entrega"], cwd=carpeta, capture_output=True, text=True).stdout.split()[0]
    return [
        sum(1 for d in subidas.iterdir() if d.is_dir()),
        sum(1 for p in subidas.glob("*/*") if p.is_dir()),
        len(videos),
        sum(1 for r in videos if r.stat().st_size > LIMITE_KB * 1024),
        sum(1 for r in todo if r.is_file() and r.name.startswith(".")),
        sum(1 for r in todo if r.is_dir() and not any(r.iterdir())),
        int(kb),
    ]


def archivos(raiz: Path) -> dict[str, int]:
    """{ruta relativa: bytes} de todos los archivos (ocultos incluidos) debajo de `raiz`."""
    return {r.relative_to(raiz).as_posix(): r.stat().st_size for r in sorted(raiz.rglob("*")) if r.is_file()}


def carpetas(raiz: Path) -> list[str]:
    return sorted(r.relative_to(raiz).as_posix() for r in raiz.rglob("*") if r.is_dir())


def limpia(carpeta: Path) -> tuple[dict[str, int], list[str]]:
    """Cómo debe quedar entrega/: sus archivos sin la basura, y solo las carpetas que conservan algún archivo."""
    entrega = carpeta / "entrega"
    buenos = {ruta: peso for ruta, peso in archivos(entrega).items() if not _es_basura(Path(ruta))}
    con_algo = {padre.as_posix() for ruta in buenos for padre in Path(ruta).parents if padre.as_posix() != "."}
    return buenos, sorted(con_algo)


def respuestas(semilla: int, carpeta: Path) -> dict:
    subidas = carpeta / "entrega" / "subidas"
    dias = sorted(d.name for d in subidas.iterdir() if d.is_dir())
    salida = subprocess.run(["du", "-sk", *dias], cwd=subidas, capture_output=True, text=True).stdout
    ocupado = {linea.split("\t", 1)[1].rstrip("/"): int(linea.split()[0]) for linea in salida.splitlines() if linea.strip()}
    return {"logs": sum(1 for _ in (carpeta / "entrega" / "logs").iterdir()), "dia_mas_pesado": max(ocupado, key=ocupado.get)}
