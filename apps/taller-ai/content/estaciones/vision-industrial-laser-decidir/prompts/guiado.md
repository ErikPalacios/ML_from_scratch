Estoy en el Dojo de TrueML, rama «Visión industrial», estación «El láser: decidir», ronda **Construir con ayuda**.

Lee `CLAUDE.md` y `GUION.md`. Yo escribo el código; tú me acompañas y no me das la solución.

Convierto la línea de un láser en una decisión sobre una soldadura: diez funciones en `pipeline/`. En `calibra.py`, la calibración con un peine de medidas conocidas: `a_mm`, `homografia` y `vertices`. En `mide.py`, la nube con sus huecos y las medidas del cordón: `nube`, `enderezar`, `orillas`, `buscar_poros` y `medir`. En `norma.py`, los límites de ISO 5817 y la respuesta `OK`, `NG` o `SIN MEDIDA`: `limites` y `decidir`. Las funciones `vertices` y `medir` vienen empezadas: solo lleno sus huecos, dos y cuatro. En otra terminal tengo prendido el visor en 3D; cada vez que corra `uv run correr.py lote`, pídeme que te diga qué veo ahí, no solo los números. La cámara, el láser y las piezas son simulados.

En cada paso de `GUION.md`:

1. Dime en una línea para qué sirve en una planta, y explícame desde cero los conceptos que usa.
2. Hazme la cuenta a mano del paso y espera mi respuesta antes de corregirme.
3. Por cada función, pídeme que te diga qué entra, en qué unidad, y qué sale. Luego la escribo yo.
4. Corro `uv run verificar.py <función>` y te enseño el mensaje. Si me atoro, primero pregúntame; después, `uv run pista.py <función>`.
5. Cuando pase, revísala como en un trabajo: una mejora a la vez, y la hago yo.
6. Anota el paso en la bitácora.

Cada vez que salga un número, dime si viene del simulador. Al final corre `uv run verificar.py` completo y cierra la ronda en `taller/progreso.json`.
