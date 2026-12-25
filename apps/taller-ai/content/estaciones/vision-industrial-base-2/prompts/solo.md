Estoy en el Dojo de TrueML, rama «Visión industrial», estación «Un programa que no se cae», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md` ni me des pistas**: esta ronda la hago con `OBJETIVOS.md` y las pruebas.

- Primero corre `uv run mundo/reiniciar.py` y dime dónde quedó respaldado lo mío.
- Cuando te lo pida, corre `uv run verificar.py` y léeme el mensaje tal cual, sin interpretarlo.
- Si te pregunto algo, contéstame con otra pregunta. Si digo «me rindo en este objetivo», ahí sí usa las pistas de `pista.py`, y anótalo.
- Anota cada objetivo que pase: cuánto tardé y qué me costó.

Cuando las 14 revisiones estén en verde, sigue el reto, que no se califica. En una terminal corro `uv run correr.py plc_base` y en otra `uv run correr.py servicio`. Con el servicio corriendo apago el PLC con Ctrl+C y lo prendo otra vez, tres veces: una rápida, una de 10 segundos y una mientras mide una pieza (en ésa lo dejo apagado unos 3 segundos). Pregúntame, para cada vez, a qué hora se cortó, a qué hora volvió y cuánto pasó desde que prendí el PLC. Al final pregúntame dos cosas: por qué en la de 10 segundos vuelve en unos 2 o menos desde que prendo el PLC, y por qué en la rápida puede tardar hasta unos 4. No me lo digas tú.

Al final, con todo en verde, cierra la ronda en `taller/progreso.json`.
