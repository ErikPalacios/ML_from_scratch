Estoy en el Dojo de TrueML, rama «Visión industrial», estación «El láser: conectar», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md` ni me des pistas**: esta ronda la hago con `OBJETIVOS.md` y las pruebas.

- Primero corre `uv run mundo/reiniciar.py` y dime dónde quedó respaldado lo mío.
- Cuando te lo pida, corre `uv run verificar.py` y léeme el mensaje tal cual, sin interpretarlo.
- Si te pregunto algo, contéstame con otra pregunta. Si digo «me rindo en este objetivo», ahí sí usa las pistas de `pista.py`, y anótalo.
- Anota cada objetivo que pase: cuánto tardé y qué me costó.

Cuando las revisiones estén en verde, sigue el reto, que no se califica: tres piezas malas seguidas y una cuarta buena, con el operador oprimiendo Reponer al principio y en el segundo 20. Antes de correr nada, pídeme que escriba en `BITACORA.md` a qué segundo se detiene la banda, qué le pasa a la tercera, a qué segundo vuelve a arrancar y qué le pasa a la cuarta. Luego corro `uv run correr.py casos --piezas "100 no pasa, 700 no pasa, 1300 no pasa, 1900 pasa" --reponer 0.1,20`. Donde no coincida, pregúntame qué renglón de mi `Celda` lo decide; no me lo digas tú. Al final, lo mismo con `--reponer 0.1,15`.

Al final, con todo en verde, cierra la ronda en `taller/progreso.json`.
