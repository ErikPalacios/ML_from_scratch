Estoy en el Dojo de TrueML, rama «Visión industrial», estación «El láser: decidir», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md` ni me des pistas**: esta ronda la hago con `OBJETIVOS.md` y las pruebas.

- Primero corre `uv run mundo/reiniciar.py` y dime dónde quedó respaldado lo mío.
- Cuando te lo pida, corre `uv run verificar.py` y léeme el mensaje tal cual, sin interpretarlo.
- Si te pregunto algo, contéstame con otra pregunta. Si digo «me rindo en este objetivo», ahí sí usa las pistas de `pista.py`, y anótalo.
- Anota cada objetivo que pase: cuánto tardé y qué me costó.

Las revisiones `bloque`, `lote` y `plano` no piden escribir nada: corren con mi calibración guardada y con `config.toml`, así que antes corro `uv run correr.py calibra` con mis funciones nuevas. Cuando las 14 estén en verde, sigue el reto, que no se califica: engañar a mi programa. Fabrico una pieza con un defecto que una persona sí apartaría y que a mi programa le salga `OK`. Empiezo con `uv run correr.py lote --defecto "socavado 20 40 0.6 1"`, que sí lo ve, y voy cambiando los números. Antes de cada corrida, pídeme que diga qué espero que salga. En `BITACORA.md` anoto el defecto más grande que se me escapó, qué renglón de mi código lo dejó pasar y qué perdería si lo cambio; no me digas tú cuál es el renglón. Al final hazme dos preguntas: qué le diría al cliente sobre lo que mi sistema no detecta, y qué revisaría si antes de arrancar solo pudiera revisar una cosa: una pieza buena, el bloque o la placa plana.

Al final, con todo en verde, cierra la ronda en `taller/progreso.json`.
