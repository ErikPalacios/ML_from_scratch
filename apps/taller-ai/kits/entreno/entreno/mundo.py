"""Alba en miniatura: genera, siempre con semilla, los datos de los ejercicios y del mundo.

Alba es el marketplace ficticio de Sensei: ≈ 2.5 M publicaciones al día, ≈ 3 fotos por publicación, 500 categorías,
quien vende en Ciudad de México, logs en UTC, umbral de baja confianza 0.3 y el modelo `resnet50-2026-10-01`.
Aquí todo es chico y sintético: nada se baja de internet. Los videos de producto se hacen con ffmpeg (testsrc2 + drawbox,
y drawtext si tu ffmpeg lo trae), con la rotación y la hora de grabación en los metadatos, como los graba un teléfono.
"""

from __future__ import annotations

import csv
import json
import random
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

UTC = timezone.utc

CATEGORIAS = [
    "Lámparas", "Iluminación", "Ropa de bebé", "Bicicletas", "Celulares", "Muebles de sala", "Juguetes",
    "Herramientas", "Libros", "Tenis", "Relojes", "Cocina", "Bolsas", "Videojuegos", "Plantas", "Guitarras",
    "Cámaras de fotos", "Perfumes", "Mascotas", "Electrodomésticos", "Lentes de sol", "Joyería", "Colchones",
    "Ropa deportiva", "Audífonos",
]
TELEFONOS = ["iPhone 13", "iPhone 15", "Galaxy A54", "Moto G84", "Redmi Note 13", "Pixel 8"]
VERSIONES = ["resnet50-2026-10-01", "resnet50-2026-11-01"]
UMBRAL_BAJA_CONFIANZA = 0.3
LUNES = datetime(2026, 11, 2, tzinfo=UTC)  # la semana del mundo: lunes 2 a domingo 8 de noviembre de 2026

PRODUCTOS = {
    "Lámparas": "Lámpara de pie", "Iluminación": "Tira de luz LED", "Ropa de bebé": "Mameluco de algodón",
    "Bicicletas": "Bicicleta de montaña", "Celulares": "Celular 128 GB", "Muebles de sala": "Sillón de dos plazas",
    "Juguetes": "Carrito de control remoto", "Herramientas": "Taladro inalámbrico", "Libros": "Novela de bolsillo",
    "Tenis": "Tenis para correr", "Relojes": "Reloj de pulsera", "Cocina": "Olla de presión", "Bolsas": "Bolsa de mano",
    "Videojuegos": "Control inalámbrico", "Plantas": "Monstera en maceta", "Guitarras": "Guitarra acústica",
    "Cámaras de fotos": "Cámara con lente 50 mm", "Perfumes": "Perfume 100 ml", "Mascotas": "Cama para perro",
    "Electrodomésticos": "Licuadora", "Lentes de sol": "Lentes de sol polarizados", "Joyería": "Anillo de plata",
    "Colchones": "Colchón matrimonial", "Ropa deportiva": "Sudadera deportiva", "Audífonos": "Audífonos de diadema",
}
ADJETIVOS = ["casi nueva", "como nuevo", "usado", "seminuevo", "de colección", "sin caja", "con garantía", "poco uso"]


def iso(fecha: datetime) -> str:
    """Fecha en UTC con Z, como la escriben los logs de Alba."""
    return fecha.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def id_publicacion(rng: random.Random) -> str:
    return f"P-{rng.randint(100000, 999999)}"


def id_vendedor(rng: random.Random) -> str:
    return f"V-{rng.randint(10000, 99999)}"


# ---------------------------------------------------------------- publicaciones (CSV y Parquet)

COLUMNAS_PUBLICACIONES = ["publicacion_id", "vendedor_id", "titulo", "categoria", "precio_mxn", "fotos", "videos", "creada_utc"]


def publicaciones(rng: random.Random, n: int, multilinea: int = 0, nulos: bool = True) -> list[dict]:
    """n publicaciones de la semana. `multilinea` títulos traen un salto de línea adentro (como los pega quien vende)."""
    ids: set[str] = set()
    filas = []
    for _ in range(n):
        pid = id_publicacion(rng)
        while pid in ids:
            pid = id_publicacion(rng)
        ids.add(pid)
        categoria = rng.choice(CATEGORIAS)
        creada = LUNES + timedelta(seconds=rng.randint(0, 7 * 86400 - 1))
        filas.append({
            "publicacion_id": pid,
            "vendedor_id": id_vendedor(rng),
            "titulo": f"{PRODUCTOS[categoria]} {rng.choice(ADJETIVOS)}",
            "categoria": categoria,
            "precio_mxn": round(rng.uniform(80, 25000), 2),
            "fotos": rng.choice([1, 2, 3, 3, 3, 4, 5]),
            "videos": rng.choice([0, 0, 0, 1, 1, 2, 3]),
            "creada_utc": iso(creada),
        })
    if nulos:  # quien vende no siempre pone precio, y algunas publicaciones viejas no guardaron la categoría
        for fila in rng.sample(filas, max(1, n // 25)):
            fila["precio_mxn"] = None
        for fila in rng.sample(filas, max(1, n // 40)):
            fila["categoria"] = None
    # el salto de línea va en filas del medio: la última fila queda limpia
    for fila in rng.sample(filas[1:-1], min(multilinea, max(0, n - 2))):
        fila["titulo"] = fila["titulo"] + "\nenvío gratis"
    return filas


def escribir_csv(filas: list[dict], ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(filas[0].keys()), lineterminator="\n")
        escritor.writeheader()
        for fila in filas:
            escritor.writerow({k: ("" if v is None else v) for k, v in fila.items()})


def escribir_parquet(filas: list[dict], ruta: Path) -> None:
    import pandas as pd

    ruta.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(filas).to_parquet(ruta, index=False)


# ---------------------------------------------------------------- logs del clasificador (JSON lines)

def logs(rng: random.Random, carpeta: Path, dias: int, por_dia: int, tasa_504: float = 0.06,
         publicacion_ids: list[str] | None = None) -> list[Path]:
    """Un archivo por día: logs/predicciones-AAAA-MM-DD.jsonl. Una línea = una foto clasificada (o un error).

    Las líneas con error no traen top1 ni prob (van en null). Algunos request_id y latencias contienen «504»
    a propósito: buscar el texto 504 no es lo mismo que buscar el estado 504.
    """
    carpeta.mkdir(parents=True, exist_ok=True)
    pesos = [rng.random() ** 2 for _ in CATEGORIAS]
    escritos = []
    for dia in range(dias):
        fecha = LUNES + timedelta(days=dia)
        version = VERSIONES[0] if dia < 3 else VERSIONES[1]  # el rollout llega a mitad de semana
        lineas = []
        for _ in range(por_dia):
            momento = fecha + timedelta(seconds=rng.randint(0, 86399), milliseconds=rng.randint(0, 999))
            sorteo = rng.random()
            estado = 504 if sorteo < tasa_504 else (429 if sorteo < tasa_504 + 0.01 else 200)
            pid = rng.choice(publicacion_ids) if publicacion_ids else id_publicacion(rng)
            request_id = f"r-{rng.randint(0, 0xFFFFF):05x}"
            if rng.random() < 0.02:
                request_id = f"r-504{rng.randint(0, 0xFF):02x}"
            latencia = rng.randint(18, 240) if estado == 200 else rng.choice([504, 1000, 1000, 1000])
            if estado == 200:
                top1 = rng.choices(CATEGORIAS, weights=pesos)[0]
                prob = round(rng.betavariate(5, 2), 3)
            else:
                top1, prob = None, None
            lineas.append((momento, {
                "ts": momento.strftime("%Y-%m-%dT%H:%M:%S.") + f"{momento.microsecond // 1000:03d}Z",
                "request_id": request_id,
                "publicacion_id": pid,
                "foto": rng.randint(1, 3),
                "model_version": version,
                "status": estado,
                "top1": top1,
                "prob": prob,
                "latencia_ms": latencia,
            }))
        lineas.sort(key=lambda par: par[0])
        ruta = carpeta / f"predicciones-{fecha:%Y-%m-%d}.jsonl"
        with ruta.open("w", encoding="utf-8") as archivo:
            for _, linea in lineas:
                archivo.write(json.dumps(linea, ensure_ascii=False) + "\n")
        escritos.append(ruta)
    return escritos


# ---------------------------------------------------------------- videos de producto

@lru_cache(maxsize=None)
def tiene_filtro(nombre: str) -> bool:
    salida = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    return any(linea.split()[1:2] == [nombre] for linea in salida.splitlines() if len(linea.split()) > 1)


@lru_cache(maxsize=None)
def tiene_codificador(nombre: str) -> bool:
    salida = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    return any(linea.split()[1:2] == [nombre] for linea in salida.splitlines() if len(linea.split()) > 1)


def revisar_ffmpeg() -> None:
    for programa in ("ffmpeg", "ffprobe"):
        if shutil.which(programa) is None:
            raise SystemExit(f"No encuentro {programa}. En la Mac: brew install ffmpeg · En WSL2: sudo apt install ffmpeg")


def _correr(comando: list[str]) -> None:
    resultado = subprocess.run(comando, capture_output=True, text=True)
    if resultado.returncode != 0:
        raise RuntimeError(f"ffmpeg falló ({' '.join(comando[:6])} …):\n{resultado.stderr[-1500:]}")


def video(ruta: Path, segundos: float, ancho: int, alto: int, fps: int = 30, rotacion: int = 0,
          audio: bool = True, creado: str | None = None, texto: str = "", color: str = "orange") -> None:
    """Un video de producto sintético. `ancho`×`alto` es como se guardan los pixeles; `rotacion` va en los metadatos
    (display matrix), igual que un teléfono que graba de lado y le dice al reproductor que lo gire."""
    revisar_ffmpeg()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.stem + ".sin-rotar.mp4")
    filtros = [f"drawbox=x='mod(t*{max(20, ancho // 3)},{max(1, ancho - ancho // 4)})':y={alto // 3}:"
               f"w={ancho // 4}:h={alto // 4}:color={color}@0.9:t=fill"]
    if texto and tiene_filtro("drawtext"):
        filtros.append(f"drawtext=text='{texto}':x=8:y=8:fontsize={max(10, alto // 18)}:fontcolor=white:box=1:boxcolor=black@0.5")
    codec = ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"] if tiene_codificador("libx264") else ["-c:v", "mpeg4", "-q:v", "5"]
    comando = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
               "-f", "lavfi", "-i", f"testsrc2=size={ancho}x{alto}:rate={fps}:duration={segundos}"]
    if audio:
        comando += ["-f", "lavfi", "-i", f"sine=frequency={220 + len(texto) * 20}:duration={segundos}"]
    comando += ["-vf", ",".join(filtros), *codec]
    if audio:
        comando += ["-c:a", "aac", "-b:a", "48k", "-shortest"]
    if creado:
        comando += ["-metadata", f"creation_time={creado}"]
    comando += [str(temporal if rotacion else ruta)]
    _correr(comando)
    if rotacion:
        try:
            _correr(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-display_rotation", str(rotacion),
                     "-i", str(temporal), "-c", "copy", "-map_metadata", "0", str(ruta)])
        except RuntimeError:  # ffmpeg viejo (< 6): la rotación va en la etiqueta rotate
            _correr(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(temporal), "-c", "copy",
                     "-map_metadata", "0", "-metadata:s:v:0", f"rotate={rotacion}", str(ruta)])
        temporal.unlink()


def relleno(ruta: Path, tamano: int) -> None:
    """Un archivo del tamaño de un video, sin contenido (los ejercicios de rutas no necesitan video de verdad)."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("wb") as archivo:
        archivo.write(b"\0" * tamano)


# ---------------------------------------------------------------- subidas: carpetas con videos y meta.json

def subidas(rng: random.Random, carpeta: Path, n_publicaciones: int, dias: int = 3, reales: bool = False,
            con_espacios: int = 0, basura_mac: int = 0, mayusculas: int = 0, tamanos: tuple[int, int] = (20_000, 900_000),
            otros_archivos: bool = True) -> list[dict]:
    """subidas/<fecha>/<publicacion_id>/{meta.json, video_1.mp4, …}. Devuelve los meta.

    reales=False escribe archivos de relleno (rápido); reales=True hace videos chicos con ffmpeg.
    con_espacios: cuántos videos se llaman «video 2.mp4» (con espacio), como los renombra quien vende.
    basura_mac: cuántos «._video_1.mp4» y .DS_Store aparecen (los deja macOS al copiar a una USB).
    mayusculas: cuántos terminan en .MP4.
    """
    metas = []
    videos_todos: list[Path] = []
    usados: set[str] = set()
    for _ in range(n_publicaciones):
        pid = id_publicacion(rng)
        while pid in usados:
            pid = id_publicacion(rng)
        usados.add(pid)
        dia = LUNES + timedelta(days=rng.randrange(dias))
        subida = dia + timedelta(seconds=rng.randint(6 * 3600, 23 * 3600))
        carpeta_pub = carpeta / f"{dia:%Y-%m-%d}" / pid
        telefono = rng.choice(TELEFONOS)
        meta = {"publicacion_id": pid, "vendedor_id": id_vendedor(rng), "subida_utc": iso(subida),
                "telefono": telefono, "videos": []}
        for n in range(1, rng.choice([1, 1, 2, 2, 3]) + 1):
            segundos = round(rng.uniform(5, 40), 1) if not reales else rng.choice([2, 3, 4])
            vertical = rng.random() < 0.7
            rotacion = rng.choice([0, -90, -90, 90]) if vertical else 0
            creado = None if rng.random() < 0.2 else iso(subida - timedelta(minutes=rng.randint(2, 600)))
            con_audio = rng.random() > 0.2
            nombre = f"video_{n}.mp4"
            ruta = carpeta_pub / nombre
            if reales:
                ancho, alto = (320, 180) if rotacion in (90, -90) else ((180, 320) if vertical else (320, 180))
                video(ruta, segundos, ancho, alto, fps=rng.choice([24, 30, 30, 60]), rotacion=rotacion,
                      audio=con_audio, creado=creado, texto=pid, color=rng.choice(["orange", "red", "blue", "green"]))
            else:
                relleno(ruta, rng.randint(*tamanos))
            videos_todos.append(ruta)
            meta["videos"].append({"archivo": nombre, "segundos": segundos, "creado": creado,
                                   "rotacion": rotacion, "audio": con_audio})
        carpeta_pub.mkdir(parents=True, exist_ok=True)
        if otros_archivos and rng.random() < 0.5:
            (carpeta_pub / "miniatura.jpg").write_bytes(b"\xff\xd8\xff" + b"\0" * rng.randint(2000, 9000))
        metas.append((carpeta_pub, meta))
    # nombres raros que sí pasan en la vida real
    candidatos = [r for r in videos_todos]
    rng.shuffle(candidatos)
    for ruta in candidatos[:con_espacios]:
        nueva = ruta.with_name(ruta.stem.replace("_", " ") + ruta.suffix)
        ruta.rename(nueva)
        _renombrar_en_meta(metas, ruta, nueva)
    for ruta in candidatos[con_espacios:con_espacios + mayusculas]:
        if not ruta.exists():
            continue
        nueva = ruta.with_suffix(".MP4")
        ruta.rename(nueva)
        _renombrar_en_meta(metas, ruta, nueva)
    for ruta in candidatos[:basura_mac]:
        carpeta_video = ruta.parent
        (carpeta_video / ".DS_Store").write_bytes(b"\0\0\0\1Bud1" + b"\0" * 200)
        (carpeta_video / ("._" + ruta.name.replace(" ", "_"))).write_bytes(b"\0\5\26\7" + b"\0" * 160)
    for carpeta_pub, meta in metas:
        (carpeta_pub / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return [meta for _, meta in metas]


def _renombrar_en_meta(metas: list, vieja: Path, nueva: Path) -> None:
    for carpeta_pub, meta in metas:
        if carpeta_pub == vieja.parent:
            for item in meta["videos"]:
                if item["archivo"] == vieja.name:
                    item["archivo"] = nueva.name


# ---------------------------------------------------------------- el mundo completo de la semana 0

SEMILLA_MUNDO = 2026


def generar_mundo(destino: Path, avisar=print) -> None:
    """mundo/: publicaciones.csv y .parquet, logs/ de una semana y subidas/ con videos de producto de verdad."""
    rng = random.Random(SEMILLA_MUNDO)
    destino.mkdir(parents=True, exist_ok=True)
    avisar("publicaciones (2,000 filas, CSV y Parquet)…")
    filas = publicaciones(rng, 2000, multilinea=6)
    escribir_csv(filas, destino / "publicaciones.csv")
    escribir_parquet(filas, destino / "publicaciones.parquet")
    avisar("logs del clasificador (7 días)…")
    logs(rng, destino / "logs", dias=7, por_dia=3000, publicacion_ids=[f["publicacion_id"] for f in filas])
    avisar("videos de producto con ffmpeg (≈ 15 videos chicos)…")
    subidas(rng, destino / "subidas", n_publicaciones=7, dias=3, reales=True, con_espacios=1, otros_archivos=True)
    (destino / ".listo").write_text(f"semilla {SEMILLA_MUNDO}\n")
