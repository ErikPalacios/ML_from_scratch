---
titulo: "ver v0: mira cualquier archivo en un segundo"
tipo: reto
area: Python
tema: "Tu primera herramienta de terminal"
semana: 5
minutos: 45
solucion_en: ver
archivos: [ver.py]
---

# Reto del sábado · `ver` v0

**Tipo:** Reto · **≈ 45 min** · tu archivo: `ver/ver.py` (en la raíz del kit, no en esta carpeta)

Todo el Entreno empieza igual: **antes de escribir código, mira los datos**. `ver` es la herramienta que te vas a
hacer para eso, y la vas a usar hasta el último día. Hoy nace con dos formatos: CSV y mp4. Cada módulo le agrega uno
(Parquet, arreglos de numpy, imágenes, JSON, SQLite).

```bash
uv run python ver/ver.py mundo/publicaciones.csv
uv run python ver/ver.py mundo/subidas/2026-11-02/P-…/video_1.mp4
```

Términos nuevos:

- **`ffprobe`**: viene con ffmpeg y describe un video sin abrirlo. `ffprobe -v error -show_format -show_streams -of
  json video.mp4` lo imprime en JSON, fácil de leer desde Python.
- **Stream**: un mp4 es una caja con pistas adentro: una de video, casi siempre una de audio. Cada una con su **códec**
  (*codec*, la forma de comprimirla: `h264`, `aac`).
- **fps** (*frames per second*): cuadros por segundo. ffprobe lo da como fracción en `r_frame_rate` (`30/1`).
- **dtype**: el tipo de cada columna para pandas (`int64`, `float64`, `str`…).
- **`sys.argv`**: la lista de lo que escribiste después del nombre del programa en la terminal.
- **`subprocess.run`**: corre otro programa (como `ffprobe`) desde Python y te da lo que imprimió.

## Qué tiene que hacer

`ver/ver.py` tiene una función y se puede correr desde la terminal.

**`describir(ruta) -> dict`**, con `ruta` como `Path` o texto:

- Para un **`.csv`**: `{"tipo": "csv", "filas": …, "columnas": [...], "dtypes": {columna: "int64", …},
  "nulos": {columna: cuántos vacíos, …}, "head": [las primeras 5 filas, cada una un dict]}`. `filas` no cuenta el
  encabezado; `dtypes` es `str()` del dtype que da pandas al leerlo.
- Para un **`.mp4`**: `{"tipo": "video", "duracion_s": float, "streams": [{"tipo": "video", "codec": "h264"},
  {"tipo": "audio", "codec": "aac"}], "ancho": int, "alto": int, "fps": float, "rotacion": int, "audio": bool,
  "creado": "2026-11-02T18:22:10.000000Z" o None}`.
  - `ancho` y `alto` son los del stream de video, tal como están guardados.
  - `fps` sale de `r_frame_rate`, como número (`30/1` → `30.0`).
  - `rotacion` es la que reporta ffprobe en el `side_data_list` del stream de video (`rotation`), como entero; 0 si
    no hay.
  - `creado` es la etiqueta `creation_time` del formato, tal cual, o `None` si el video no la trae.

**Desde la terminal**, `python ver/ver.py <archivo>`: imprime un resumen legible (para un CSV, que diga cuántas filas;
para un mp4, que mencione la rotación) y termina con código 0. Con un archivo que no sabe leer (`.txt`), dice que no
sabe leerlo y termina con código distinto de 0, sin traceback.

## Cómo pruebas

- `uv run entreno datos ver` genera un CSV, tres videos y un `.txt` para probar.
- `uv run entreno revisar ver` corre las pruebas con 3 semillas (genera videos con ffmpeg: tarda unos segundos más).
- Úsalo con el mundo: `uv run python ver/ver.py mundo/publicaciones.csv`.

## Para leer después

«Python, paquetes y entornos» (https://sensei.trueml.app/python-ecosistema/) y «Archivos y formatos»
(https://sensei.trueml.app/formatos/). La hoja de ffmpeg llega con el módulo de video.
