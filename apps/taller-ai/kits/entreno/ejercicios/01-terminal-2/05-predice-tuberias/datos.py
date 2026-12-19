"""Este ejercicio no necesita datos: cada comando trae los suyos. La carpeta queda vacía para que corran ahí."""

from pathlib import Path


def generar(semilla: int, carpeta: Path) -> None:
    (carpeta / "LEEME.txt").write_text("Aquí corren los comandos de entreno predecir 05-predice-tuberias.\n")
