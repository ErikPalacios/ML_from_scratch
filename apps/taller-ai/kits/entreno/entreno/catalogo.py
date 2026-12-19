"""Dónde vive cada cosa del kit y qué ejercicios hay."""

from __future__ import annotations

import importlib.util
import random
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

KIT = Path(__file__).resolve().parents[1]
EJERCICIOS = KIT / "ejercicios"
MUNDO = KIT / "mundo"
DATOS = KIT / "datos"
TALLER = KIT / "taller"
VER = KIT / "ver"

TIPOS = {
    "escribe": "Escribe",
    "inspecciona": "Inspecciona",
    "predice": "Predice",
    "bug": "Encuentra el bug",
    "repara": "Repara",
    "memoria": "De memoria",
    "reto": "Reto del sábado",
}

# El orden del Entreno: un tema a la vez. (nombre, de qué va) por semana.
SEMANAS = {
    0: ("Terminal I", "moverte y mirar"),
    1: ("Terminal II", "texto y tuberías"),
    2: ("Terminal III", "tu máquina de trabajo"),
    3: ("ffprobe y ffmpeg I", "mirar y cortar video"),
    4: ("ffprobe y ffmpeg II", "transformar video"),
    5: ("Python I", "proyecto, rutas y archivos"),
    6: ("Python II", "datos en memoria y tiempo"),
    7: ("Python III", "a escala"),
    8: ("numpy I", "arreglos"),
    9: ("numpy II", "imágenes y video como arreglos"),
    10: ("pandas I", "tablas"),
    11: ("pandas II", "tiempo y uniones"),
    12: ("SQL", "consultas sobre las mismas tablas"),
    13: ("OpenCV y PIL", "imágenes"),
    14: ("Pruebas y evaluación", "pytest y métricas"),
    15: ("Servir y operar", "de la función a un servicio"),
}


def titulo_semana(semana: int) -> str:
    nombre, de_que = SEMANAS.get(semana, (f"Semana {semana}", ""))
    return f"{nombre}: {de_que}" if de_que else nombre


@dataclass
class Ejercicio:
    carpeta: Path
    semana: int
    numero: str          # «04», o «sab» para el reto del sábado
    slug: str            # «find-pesados»
    titulo: str
    tipo: str
    area: str            # «Terminal», «Python»…: de qué parte del oficio es
    tema: str            # el tema en palabras simples: «Buscar archivos por tamaño (find, du)»
    minutos: int
    conceptos: list[str]
    solucion: Path       # dónde escribe la persona
    archivos: list[str]  # lo que tiene que haber en solucion/
    preguntas: list[dict] = field(default_factory=list)
    predicciones: list[dict] = field(default_factory=list)

    @property
    def id(self) -> str:
        return f"{self.carpeta.parent.name}/{self.carpeta.name}"

    @property
    def corto(self) -> str:
        return self.carpeta.name

    @property
    def interactivo(self) -> bool:
        """Inspecciona y Predice se pasan contestando en la CLI, no con un archivo en solucion/."""
        return self.tipo in ("inspecciona", "predice")


def _frente(texto: str) -> dict:
    if not texto.startswith("---\n"):
        return {}
    fin = texto.index("\n---", 4)
    return yaml.safe_load(texto[4:fin]) or {}


def cargar(carpeta: Path) -> Ejercicio:
    frente = _frente((carpeta / "ENUNCIADO.md").read_text(encoding="utf-8"))
    conceptos = [l.strip() for l in (carpeta / "etiquetas").read_text(encoding="utf-8").splitlines()
                 if l.strip() and not l.startswith("#")]
    preguntas_yaml = carpeta / "preguntas.yaml"
    datos_yaml = yaml.safe_load(preguntas_yaml.read_text(encoding="utf-8")) if preguntas_yaml.exists() else {}
    numero, _, slug = carpeta.name.partition("-")
    solucion = KIT / frente["solucion_en"] if frente.get("solucion_en") else carpeta / "solucion"
    return Ejercicio(
        carpeta=carpeta, semana=int(frente.get("semana", 0)), numero=numero, slug=slug,
        titulo=frente["titulo"], tipo=frente["tipo"],
        area=str(frente.get("area", "")), tema=str(frente.get("tema", "")), minutos=int(frente.get("minutos", 15)), conceptos=conceptos,
        solucion=solucion, archivos=list(frente.get("archivos") or []),
        preguntas=list(datos_yaml.get("inspeccionar") or []), predicciones=list(datos_yaml.get("predecir") or []),
    )


def todos() -> list[Ejercicio]:
    return [cargar(c) for c in sorted(EJERCICIOS.glob("*/*")) if (c / "ENUNCIADO.md").exists()]


def buscar(texto: str | None, lista: list[Ejercicio] | None = None) -> Ejercicio | None:
    """Acepta «04», «4», «find-pesados», «04-find-pesados», «sab», «ver» o la ruta completa."""
    lista = lista if lista is not None else todos()
    if not texto:
        return None
    texto = texto.strip().rstrip("/").removeprefix("ejercicios/")
    for ej in lista:
        if texto in (ej.id, ej.corto, ej.slug, ej.numero) or (texto.isdigit() and ej.numero.isdigit() and int(texto) == int(ej.numero)):
            return ej
    for ej in lista:
        if texto in ej.slug:
            return ej
    return None


# ---------------------------------------------------------------- datos de cada ejercicio, por semilla

def importar(ruta: Path, nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def modulo_datos(ej: Ejercicio):
    return importar(ej.carpeta / "datos.py", f"datos_{ej.numero}_{ej.slug.replace('-', '_')}")


def carpeta_datos(ej: Ejercicio, semilla: int) -> Path:
    return DATOS / ej.corto / f"semilla-{semilla}"


def preparar(ej: Ejercicio, semilla: int, rehacer: bool = False) -> Path:
    """Genera (una sola vez) los datos del ejercicio para esa semilla y devuelve su carpeta.

    rehacer=True los borra y los vuelve a generar: para cuando tu script movió o borró cosas ahí adentro."""
    carpeta = carpeta_datos(ej, semilla)
    marca = carpeta.with_name(carpeta.name + ".listo")  # afuera de la carpeta: no aparece en tus find ni en tus ls
    if marca.exists() and carpeta.exists() and not rehacer:
        return carpeta
    if carpeta.exists():
        shutil.rmtree(carpeta)
    carpeta.mkdir(parents=True)
    modulo_datos(ej).generar(semilla, carpeta)
    marca.write_text("")
    return carpeta


def semillas_nuevas(n: int = 3) -> list[int]:
    return random.SystemRandom().sample(range(1, 10000), n)
