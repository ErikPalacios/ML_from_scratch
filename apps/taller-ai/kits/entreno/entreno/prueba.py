"""Lo que usan los pruebas.py de cada ejercicio: correr tu solución y comparar con lo esperado.

Cada pruebas.py define funciones `prueba_<algo>(ctx)` (en orden) con un docstring que dice qué revisan. Si algo no
cuadra, `ctx.igual` levanta `Fallo` con lo que salió y lo que se esperaba.
"""

from __future__ import annotations

import atexit
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from pprint import pformat

from .catalogo import importar


class Fallo(Exception):
    """Una prueba que no pasó, con un mensaje para la persona (no un traceback)."""


def _corto(valor, limite: int = 900) -> str:
    texto = valor if isinstance(valor, str) else pformat(valor, width=100, sort_dicts=True)
    return texto if len(texto) <= limite else texto[:limite] + f"\n… ({len(texto) - limite} caracteres más)"


def entorno_shell() -> dict:
    """LC_ALL=C: el mismo orden de `sort` y la misma salida de las herramientas en la Mac y en WSL2."""
    entorno = dict(os.environ)
    entorno.update({"LC_ALL": "C", "LANG": "C"})
    return entorno


class Ctx:
    def __init__(self, datos: Path, semilla: int, solucion: Path, kit: Path):
        self.datos = datos
        self.semilla = semilla
        self.solucion = solucion
        self.kit = kit

    # ---------------------------------------------------------------- tu solución
    def archivo(self, nombre: str) -> Path:
        ruta = self.solucion / nombre
        if not ruta.exists():
            raise Fallo(f"No encontré {ruta.relative_to(self.kit)}. Créalo ahí (lo pide el ENUNCIADO.md).")
        return ruta

    def funcion(self, archivo: str, nombre: str):
        ruta = self.archivo(archivo)
        try:
            modulo = importar(ruta, f"solucion_{ruta.stem}")
        except Exception as error:  # noqa: BLE001 - se le muestra a la persona
            raise Fallo(f"{ruta.name} no se pudo importar: {type(error).__name__}: {error}") from None
        if not hasattr(modulo, nombre):
            raise Fallo(f"{ruta.name} no tiene la función `{nombre}`.")
        return getattr(modulo, nombre)

    def copia(self) -> Path:
        """Una copia nueva de la carpeta de datos (con las mismas fechas), para los scripts que mueven o borran:
        así cada prueba parte de los datos intactos y la carpeta de datos de la persona no se toca."""
        temporal = Path(tempfile.mkdtemp(prefix="entreno-copia-"))
        atexit.register(shutil.rmtree, temporal, ignore_errors=True)
        destino = temporal / self.datos.name
        shutil.copytree(self.datos, destino, symlinks=True)
        return destino

    def _correr(self, argumentos: list[str], que: str, timeout: int, en: Path | None) -> str:
        try:
            resultado = subprocess.run(argumentos, cwd=en or self.datos, capture_output=True, text=True,
                                       timeout=timeout, env=entorno_shell())
        except subprocess.TimeoutExpired:
            raise Fallo(f"{que} tardó más de {timeout} s. ¿Se quedó esperando entrada (un comando sin archivo lee stdin)?") from None
        self.ultimo_stderr = resultado.stderr.strip()
        self.ultimo_codigo = resultado.returncode
        return resultado.stdout

    def bash(self, archivo: str = "comando.sh", timeout: int = 60, en: Path | None = None) -> str:
        """Corre tu archivo con bash, parado en la carpeta de datos (o en `en`). Devuelve lo que imprime (stdout)."""
        return self._correr(["bash", str(self.archivo(archivo))], archivo, timeout, en)

    def comandos(self, archivo: str = "comandos.sh") -> list[str]:
        """Las líneas de tu archivo que son comandos: sin las vacías ni las que empiezan con #."""
        texto = self.archivo(archivo).read_text(encoding="utf-8")
        return [l.strip() for l in texto.splitlines() if l.strip() and not l.strip().startswith("#")]

    def linea(self, comando: str, timeout: int = 60, en: Path | None = None) -> str:
        """Corre una sola línea con bash, parado en la carpeta de datos (o en `en`)."""
        return self._correr(["bash", "-c", comando], f"«{comando}»", timeout, en)

    # ---------------------------------------------------------------- comparar
    def igual(self, salio, esperado, que: str) -> None:
        if salio != esperado:
            extra = ""
            if getattr(self, "ultimo_stderr", ""):
                extra = f"\n  y en stderr:\n{_corto(self.ultimo_stderr, 600)}"
            raise Fallo(f"{que}\n  salió:\n{_corto(salio)}\n  se esperaba:\n{_corto(esperado)}{extra}")

    def cierto(self, condicion: bool, mensaje: str) -> None:
        if not condicion:
            raise Fallo(mensaje)


def lineas(texto: str) -> list[str]:
    """Las líneas no vacías, sin espacios de sobra (wc y uniq -c alinean distinto en la Mac y en Linux)."""
    return [" ".join(l.split()) for l in texto.splitlines() if l.strip()]


def enteros(texto: str) -> list[int]:
    return [int(n) for n in re.findall(r"-?\d+", texto)]


def sin_punto(ruta: str) -> str:
    return ruta[2:] if ruta.startswith("./") else ruta
