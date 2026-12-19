"""ver v0: mira un CSV o un mp4 en un segundo.

    uv run python ver/ver.py mundo/publicaciones.csv
    uv run python ver/ver.py mundo/subidas/2026-11-02/P-…/video_1.mp4
"""

import json
import subprocess
import sys
from pathlib import Path

import pandas as pd


def describir_csv(ruta: Path) -> dict:
    tabla = pd.read_csv(ruta)
    return {
        "tipo": "csv",
        "filas": len(tabla),
        "columnas": list(tabla.columns),
        "dtypes": {columna: str(tipo) for columna, tipo in tabla.dtypes.items()},
        "nulos": {columna: int(cuantos) for columna, cuantos in tabla.isna().sum().items()},
        "head": tabla.head(5).to_dict(orient="records"),
    }


def ffprobe(ruta: Path) -> dict:
    salida = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(ruta)],
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(salida)


def describir_video(ruta: Path) -> dict:
    info = ffprobe(ruta)
    streams = info["streams"]
    video = next(stream for stream in streams if stream["codec_type"] == "video")
    numerador, denominador = video["r_frame_rate"].split("/")
    rotacion = 0
    for lado in video.get("side_data_list", []):
        if "rotation" in lado:
            rotacion = int(lado["rotation"])
    return {
        "tipo": "video",
        "duracion_s": float(info["format"]["duration"]),
        "streams": [{"tipo": stream["codec_type"], "codec": stream["codec_name"]} for stream in streams],
        "ancho": int(video["width"]),
        "alto": int(video["height"]),
        "fps": int(numerador) / int(denominador),
        "rotacion": rotacion,
        "audio": any(stream["codec_type"] == "audio" for stream in streams),
        "creado": info["format"].get("tags", {}).get("creation_time"),
    }


LECTORES = {".csv": describir_csv, ".mp4": describir_video}


def describir(ruta) -> dict:
    ruta = Path(ruta)
    lector = LECTORES.get(ruta.suffix.lower())
    if lector is None:
        raise ValueError(f"ver v0 no sabe leer {ruta.suffix or 'archivos sin extensión'} (sabe: {', '.join(LECTORES)})")
    return lector(ruta)


def imprimir(ruta: Path, resumen: dict) -> None:
    print(f"{ruta}  ({ruta.stat().st_size:,} bytes)")
    if resumen["tipo"] == "csv":
        print(f"{resumen['filas']} filas × {len(resumen['columnas'])} columnas")
        for columna in resumen["columnas"]:
            print(f"  {columna:<16} {resumen['dtypes'][columna]:<10} nulos: {resumen['nulos'][columna]}")
        print(pd.DataFrame(resumen["head"]).to_string(index=False))
    else:
        streams = ", ".join(f"{stream['tipo']} ({stream['codec']})" for stream in resumen["streams"])
        print(f"duración: {resumen['duracion_s']:.2f} s · {resumen['ancho']}×{resumen['alto']} · {resumen['fps']:g} fps")
        print(f"streams: {streams}")
        print(f"rotación: {resumen['rotacion']}° · audio: {'sí' if resumen['audio'] else 'no'} · "
              f"grabado: {resumen['creado'] or '(sin hora de grabación)'}")


def main() -> int:
    if len(sys.argv) != 2:
        print("uso: python ver/ver.py <archivo>", file=sys.stderr)
        return 2
    ruta = Path(sys.argv[1])
    if not ruta.exists():
        print(f"no existe: {ruta}", file=sys.stderr)
        return 1
    try:
        resumen = describir(ruta)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    imprimir(ruta, resumen)
    return 0


if __name__ == "__main__":
    sys.exit(main())
