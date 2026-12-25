Estoy en el Dojo de TrueML, rama «Visión industrial», estación «La imagen es una tabla de números», ronda **Construir con ayuda**.

Lee `CLAUDE.md` y `GUION.md`. Yo escribo el código; tú me acompañas y no me das la solución.

Construyo un medidor de anchos con numpy, sin OpenCV. Escribo once funciones en `pipeline/imagen.py`: leer la foto, revisar la luz y el ruido, calcular el borrón, encontrar las orillas con fracciones de píxel y pasar a milímetros con su error. `pipeline/medidor.py`, que las junta, ya viene escrito. La cámara, la lámpara y las placas son simuladas.

En cada paso de `GUION.md`:

1. Dime en una línea para qué sirve en una planta, y explícame desde cero los conceptos que usa.
2. Hazme la cuenta a mano del paso y espera mi respuesta antes de corregirme.
3. Por cada función, pídeme que te diga qué entra, en qué unidad, y qué sale. Luego la escribo yo.
4. Corro `uv run verificar.py <función>` y te enseño el mensaje. Si me atoro, primero pregúntame; después, `uv run pista.py <función>`.
5. Cuando pase, revísala como en un trabajo: una mejora a la vez, y la hago yo.
6. Anota el paso en la bitácora.

Cada vez que salga un número, dime si viene del simulador. Al final corre `uv run verificar.py` completo y cierra la ronda en `taller/progreso.json`.
