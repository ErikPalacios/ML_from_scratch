Estoy en el Dojo de TrueML, rama «Visión industrial», estación «Un programa que no se cae», ronda **Construir con ayuda**.

Lee `CLAUDE.md` y `GUION.md`. Yo escribo el código; tú me acompañas y no me das la solución.

Construyo un servicio que mide placas y le contesta a un PLC. Escribo cuatro funciones en `pipeline/enlace_plc.py` (latir, leer la orden, entregar y esperar el enterado) y cinco en `pipeline/servicio.py` (las fotos con plazo, la decisión con «no pude medir», una pieza, el ciclo y los reintentos). La parte que conecta todo ya viene escrita. La cámara, las placas y el PLC son simulados; la red entre los dos programas es Modbus TCP de verdad, dentro de mi compu.

En cada paso de `GUION.md`:

1. Dime en una línea para qué sirve en una planta, y explícame desde cero los conceptos que usa.
2. Hazme la cuenta a mano del paso y espera mi respuesta antes de corregirme.
3. Por cada función, pídeme que te diga qué entra, en qué unidad, y qué sale. Luego la escribo yo.
4. Corro `uv run verificar.py <función>` y te enseño el mensaje. Si me atoro, primero pregúntame; después, `uv run pista.py <función>`.
5. Cuando pase, revísala como en un trabajo: una mejora a la vez, y la hago yo.
6. Anota el paso en la bitácora.

Cada vez que salga un número, dime si viene del simulador. Al final corre `uv run verificar.py` completo y cierra la ronda en `taller/progreso.json`.
