"""Un árbol chico y fijo (no cambia con la semilla) para predecir a dónde llevan cd, .. y las rutas relativas."""

from pathlib import Path

ARBOL = {
    "alba/LEEME.txt": "Alba en miniatura: subidas de dos días y un log.\n",
    "alba/logs/predicciones-2026-11-02.jsonl": '{"status": 200}\n{"status": 504}\n{"status": 200}\n',
    "alba/subidas/2026-11-02/P-1001/meta.json": '{"publicacion_id": "P-1001"}\n',
    "alba/subidas/2026-11-02/P-1001/video_1.mp4": "",
    "alba/subidas/2026-11-02/P-1002/meta.json": '{"publicacion_id": "P-1002"}\n',
    "alba/subidas/2026-11-02/P-1002/video_1.mp4": "",
    "alba/subidas/2026-11-02/P-1002/video_2.mp4": "",
    "alba/subidas/2026-11-03/P-1003/.nomedia": "",
    "alba/subidas/2026-11-03/P-1003/meta.json": '{"publicacion_id": "P-1003"}\n',
    "alba/subidas/2026-11-03/P-1003/video_1.mp4": "",
}


def generar(semilla: int, carpeta: Path) -> None:
    for ruta, texto in ARBOL.items():
        archivo = carpeta / ruta
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(texto, encoding="utf-8")
    (carpeta / "alba" / "vacia").mkdir()
