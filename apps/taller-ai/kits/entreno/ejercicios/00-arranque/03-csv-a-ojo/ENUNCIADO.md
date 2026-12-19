---
titulo: Un CSV visto a ojo
tipo: inspecciona
area: Terminal
tema: "Mirar un archivo de datos sin abrirlo (head, wc)"
semana: 0
minutos: 10
---

# 03 · Un CSV visto a ojo

**Tipo:** Inspecciona · **≈ 10 min** · se pasa con `uv run entreno inspeccionar 03`

Te pasan una exportación de publicaciones de Alba en dos formatos. Antes de cargarla en un programa, la miras desde la
terminal: cuánto pesa, qué columnas trae, cuántas filas tiene y cómo termina. **Ver los datos va primero**: casi todos
los bugs de datos se notan en los primeros 30 segundos de mirarlos.

Términos nuevos:

- **CSV** (*comma-separated values*): una tabla en texto. Una fila por línea, columnas separadas por comas, y la
  primera línea es el **encabezado** (*header*) con los nombres. Si un valor trae una coma o un salto de línea, va
  entre comillas.
- **Parquet**: una tabla en un archivo binario (no se lee con `cat`). Guarda cada columna junta, con su tipo y
  comprimida.
- **`head`** / **`tail`**: imprimen las primeras / últimas líneas de un archivo (10 si no dices cuántas: `-n 3`).
- **`wc`** (*word count*): cuenta líneas (`-l`), palabras (`-w`) o bytes (`-c`).
- **Byte**: la unidad de tamaño de un archivo. Una letra sin acento ocupa 1 byte; una con acento, 2.

## Qué haces

1. `uv run entreno inspeccionar 03` te da la carpeta (los datos cambian con cada semilla).
2. Míralos con `head`, `tail`, `wc` y `ls -l`. Para la pregunta de las filas vas a necesitar algo que entienda CSV de
   verdad: `uv run python -c "import pandas as pd; print(len(pd.read_csv('publicaciones.csv')))"` desde esa carpeta
   (o lee el Parquet igual, con `pd.read_parquet`).
3. Contesta las 6 preguntas. Después, `uv run entreno predecir 03`.

## Para leer después

- «La terminal y la shell», sección «Tuberías: comandos chicos que se encadenan»: https://sensei.trueml.app/terminal/
- «Archivos y formatos» explica CSV contra Parquet a fondo: https://sensei.trueml.app/formatos/
