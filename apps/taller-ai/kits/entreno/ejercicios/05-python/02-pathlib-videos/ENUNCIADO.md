---
titulo: Todos los videos de una carpeta
tipo: escribe
area: Python
tema: "Recorrer carpetas con pathlib"
semana: 5
minutos: 15
archivos: [videos.py]
---

# 02 · Todos los videos de una carpeta

**Tipo:** Escribe · **≈ 15 min** · tu archivo: `solucion/videos.py`

Quien vende en Alba sube hasta 3 videos cortos por publicación, grabados con su teléfono. Llegan a una carpeta así:

```
subidas/
  2026-11-03/
    P-104233/
      meta.json
      video_1.mp4
      video 2.mp4        ← quien vende le cambió el nombre
    P-551920/
      video_1.MP4        ← otro teléfono, la extensión en mayúsculas
```

Escribe la función que encuentra todos los videos, para que el resto del sistema sepa qué procesar.

Términos nuevos:

- **`pathlib`**: el módulo de Python para trabajar con rutas de archivos. Una ruta es un objeto `Path`, no un texto:
  sabe partirse, unirse con `/` y buscar adentro de sí misma.
- **Ruta relativa** (*relative path*): la ruta contada desde una carpeta (`2026-11-03/P-104233/video_1.mp4`), contra
  la **absoluta** (*absolute path*), que empieza en la raíz del disco (`/home/…`).
- **Extensión** (*suffix*): lo que va del último punto al final del nombre (`.mp4`).
- **Archivo oculto** (*hidden file*): en Mac y Linux, el que empieza con punto. macOS deja `._video_1.mp4` y
  `.DS_Store` cuando copias a una USB: tienen extensión `.mp4` pero no son videos.

## Qué tiene que hacer

En `solucion/videos.py`, la función:

```python
def listar_videos(carpeta) -> list[str]:
```

- `carpeta` es la carpeta `subidas/`, como `Path` o como texto (las dos deben funcionar).
- Devuelve **todos** los videos que haya adentro, a cualquier profundidad: archivos con extensión `.mp4`, sin importar
  mayúsculas (`.mp4`, `.MP4`).
- Deja fuera los archivos ocultos.
- Cada video va como texto, relativo a `carpeta` y con `/` (por ejemplo `2026-11-03/P-104233/video 2.mp4`).
- La lista va en orden alfabético. Si no hay videos, lista vacía.

Los `.mp4` de este ejercicio son **de relleno**: tienen el tamaño de un video pero no su contenido (ffprobe no los
abre). Aquí solo importan las rutas.

## Cómo pruebas

- `uv run entreno datos 02-pathlib-videos` genera datos de prueba y te dice su carpeta. Para probar tu función a mano, desde
  `solucion/`: `uv run python -c "from videos import listar_videos; print(listar_videos('CARPETA/subidas'))"`
  (cambia CARPETA por la que te dio `entreno datos`).
- `uv run entreno revisar 02-pathlib-videos` corre las pruebas con 3 semillas y te dice qué salió y qué se esperaba.
- Los nombres cuentan: `revisar` rechaza variables como `t`, `d`, `df2` o `tmp`. Ponles el nombre de lo que guardan.

## Para leer después

En Sensei, «Python, paquetes y entornos» (https://sensei.trueml.app/python-ecosistema/) explica módulos e `import`, y
«La terminal y la shell» (https://sensei.trueml.app/terminal/) qué es una carpeta y una ruta para la terminal.
