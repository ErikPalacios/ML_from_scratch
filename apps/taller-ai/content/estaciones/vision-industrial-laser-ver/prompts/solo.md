Estoy en el Dojo de TrueML, rama «Visión industrial», estación «El láser: ver», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md` ni me des pistas**: esta ronda la hago con `OBJETIVOS.md` y las pruebas.

- Primero corre `uv run mundo/reiniciar.py` y dime dónde quedó respaldado lo mío.
- Cuando te lo pida, corre `uv run verificar.py` y léeme el mensaje tal cual, sin interpretarlo.
- Si te pregunto algo, contéstame con otra pregunta. Si digo «me rindo en este objetivo», ahí sí usa las pistas de `pista.py`, y anótalo.
- Anota cada objetivo que pase: cuánto tardé y qué me costó.

Cuando las 14 revisiones estén en verde, sigue el reto, que no se califica: elegir una sola exposición para una banda donde pasan placas normales y placas que regresan un tercio de la luz. Corro `uv run correr.py placa --exposicion N`, con y sin `--refleja 0.35`. Pídeme los cuatro números que la defienden: brillo y columnas llenas de cada placa. No me digas cuál elegirías. Al final pregúntame hasta dónde puedo subir la exposición sin que la banda pierda una sola foto (980 µs: hay un disparo cada 1,000 y 20 son de espera), y cuánto avanza la pieza mientras la foto está abierta.

Al final, con todo en verde, cierra la ronda en `taller/progreso.json`.
