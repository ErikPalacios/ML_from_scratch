# mundo/: Alba en miniatura

Lo genera `uv run entreno hoy` la primera vez (o `uv run entreno mundo`), siempre con la misma semilla, en unos
segundos. No se toca: es el mundo de los ejercicios, para caminarlo con `cd`, `ls`, `head` y `find` (y más adelante
con `jq`, `ffprobe` y tu `ver`).

Alba es el marketplace ficticio de Sensei: quien vende publica lo que vende, sube fotos (≈ 3 por publicación) y, desde
hace poco, hasta 3 videos cortos de producto grabados con su teléfono. El modelo `resnet50-2026-10-01` sugiere la
categoría de cada foto entre 500; si su probabilidad más alta es menor que 0.3, no sugiere nada.

| | Qué es |
|---|---|
| `publicaciones.csv` | 2,000 publicaciones de la semana del 2 al 8 de noviembre de 2026. Algunas sin precio o sin categoría, y unos títulos con un salto de línea adentro. |
| `publicaciones.parquet` | Las mismas, en Parquet. |
| `logs/predicciones-AAAA-MM-DD.jsonl` | El log del clasificador, un archivo por día, en UTC. Una línea por foto: `ts`, `request_id`, `publicacion_id`, `foto`, `model_version`, `status`, `top1`, `prob`, `latencia_ms`. A mitad de semana entra la versión `resnet50-2026-11-01`. |
| `subidas/<fecha>/<publicacion_id>/` | Videos de producto de verdad (chicos, hechos con ffmpeg: `testsrc2` con un cuadro que se mueve) y su `meta.json`. Algunos grabados de lado (rotación en los metadatos), alguno sin audio, alguno sin hora de grabación, uno con espacio en el nombre. |

Todo es sintético: nada se bajó de internet y nada es de una persona real.
