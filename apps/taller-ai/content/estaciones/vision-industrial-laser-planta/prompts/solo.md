Estoy en el Dojo de TrueML, rama «Visión industrial», estación «El láser: a la planta», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md` ni me des pistas**: esta ronda la hago con `OBJETIVOS.md` y las pruebas.

- Primero corre `uv run mundo/reiniciar.py` y dime dónde quedó respaldado lo mío.
- Cuando te lo pida, corre `uv run verificar.py` y léeme el mensaje tal cual, sin interpretarlo.
- Si te pregunto algo, contéstame con otra pregunta. Si digo «me rindo en este objetivo», ahí sí usa las pistas de `pista.py`, y anótalo.
- Anota cada objetivo que pase: cuánto tardé y qué me costó.

Cuando las revisiones estén en verde, y ya que pasé las seis fallas de la ronda Romper, sigue el examen de planta: `uv run correr.py examen`. **No me digas la causa ni la busques tú**: no abras `mundo/`, `.taller/` ni corras `verificar.py` mientras dure. Pregúntame qué veo en `instalacion/datos/bitacora.txt`, qué cambió entre `soldadura.prom` y `ayer.prom`, y qué medida separaría a mis dos mejores sospechas. Contesto con `--respuesta` antes de arreglar nada, y cierro con `--entregar`. Al final reviso contigo mi reporte de falla de cinco renglones: qué se veía, qué medí, qué era, qué hice y qué la habría avisado antes. Señala lo que no esté respaldado por un número. Son dos exámenes.

Al final, con todo en verde, cierra la ronda en `taller/progreso.json`.
