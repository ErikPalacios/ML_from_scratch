Estoy en el Dojo de TrueML, rama «Visión industrial», estación «El láser: ver», ronda **Construir con ayuda**.

Lee `CLAUDE.md` y `GUION.md`. Yo escribo el código; tú me acompañas y no me das la solución.

Escribo los ojos de un láser que mide soldaduras: ocho funciones en `pipeline/`. Las cuentas de la óptica, de milímetros a píxeles, la sombra, la foto simulada, el piso del grano, el ritmo de la cámara y dos maneras de encontrar la línea entre dos píxeles. Las funciones `optica` y `cuadro` vienen empezadas: solo lleno sus huecos. En otra terminal tengo prendido el visor en 3D; después de cada función que lo mueva, pídeme que corra `uv run correr.py ver` y que te diga qué cambió. La cámara, el láser y las piezas son simulados.

En cada paso de `GUION.md`:

1. Dime en una línea para qué sirve en una planta, y explícame desde cero los conceptos que usa.
2. Hazme la cuenta a mano del paso y espera mi respuesta antes de corregirme.
3. Por cada función, pídeme que te diga qué entra, en qué unidad, y qué sale. Luego la escribo yo.
4. Corro `uv run verificar.py <función>` y te enseño el mensaje. Si me atoro, primero pregúntame; después, `uv run pista.py <función>`.
5. Cuando pase, revísala como en un trabajo: una mejora a la vez, y la hago yo.
6. Anota el paso en la bitácora.

Cada vez que salga un número, dime si viene del simulador. Al final corre `uv run verificar.py` completo y cierra la ronda en `taller/progreso.json`.
