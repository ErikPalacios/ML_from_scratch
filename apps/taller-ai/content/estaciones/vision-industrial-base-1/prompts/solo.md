Estoy en el Dojo de TrueML, rama «Visión industrial», estación «La imagen es una tabla de números», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md` ni me des pistas**: esta ronda la hago con `OBJETIVOS.md` y las pruebas.

- Primero corre `uv run mundo/reiniciar.py` y dime dónde quedó respaldado lo mío.
- Cuando te lo pida, corre `uv run verificar.py` y léeme el mensaje tal cual, sin interpretarlo.
- Si te pregunto algo, contéstame con otra pregunta. Si digo «me rindo en este objetivo», ahí sí usa las pistas de `pista.py`, y anótalo.
- Anota cada objetivo que pase: cuánto tardé y qué me costó.

Cuando las 16 revisiones estén en verde, sigue el reto del celular, que no se califica: sobre una hoja blanca, con el celular en la misma posición y a la misma altura, fotografío una tarjeta oscura del tamaño de las de banco (85.60 mm de largo) y otra cosa oscura de orillas rectas, las dos con el lado largo a lo ancho de la foto. Las paso con `uv run mundo/convierte.py`; los dos .pgm deben tener las mismas filas. Las recorto con mi función, saco la escala con la tarjeta y mido la otra. Pregúntame cuánto difiere contra una regla y por qué. Al final pregúntame por qué una moneda, medida igual, saldría más chica; no me lo digas tú.

Al final, con todo en verde, cierra la ronda en `taller/progreso.json`.
