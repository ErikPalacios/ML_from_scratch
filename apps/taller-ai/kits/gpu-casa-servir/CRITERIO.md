# El criterio, escrito antes de medir

Se escribió el 2026-12-12, antes de que ninguna configuración se cargara en la laptop. Sus números viven en `caso.env` (`TTFT_P95_MS`, `TPOT_P95_MS`, `ERRORES_MAX`, `DESEMPATE_MS`) y `pipeline/carga.py` guarda su huella (sha256) en cada `carga.json`. Si alguien los cambia después de medir, `pipeline/informe.py` lo nota y esa medición no cuenta: hay que volver a medir.

**Por qué antes.** Si el criterio se escoge viendo los resultados, siempre gana el motor que uno ya quería: basta con mover la raya hasta donde caiga. Escrito antes, la medición decide.

## Qué es «atender» a N personas

Con N personas a la vez (cada una manda su siguiente pregunta en cuanto le contestan la anterior, 3 preguntas cada una):

1. **Ninguna pregunta falla** (`ERRORES_MAX=0`). Una respuesta que no llega es peor que una lenta.
2. **El p95 del tiempo a la primera palabra (TTFT) es ≤ 3,000 ms** (`TTFT_P95_MS`). Es la cifra del caso: «≤ 3 s al primer token para quien ya tiene turno». p95 y no el promedio: 19 de cada 20 preguntas tienen que cumplir, no «en promedio».
3. **El p95 del tiempo entre palabras (TPOT) es ≤ 150 ms** (`TPOT_P95_MS`): ≈ 6.7 tokens por segundo para cada persona, unas 5 palabras por segundo, más rápido de lo que se lee. **[supuesto]**: el caso no fija esta cifra.

**Cuántos atiende** = el nivel más alto de la escalera (1, 2, 4, 8) en el que ÉL y TODOS LOS DE ABAJO cumplen. Si con 4 falla y con 8 «pasa», atiende a 2: lo de 8 fue suerte.

## Cuál motor usa la estación 8

1. Fuera las configuraciones que no arrancaron y las que se midieron con otro criterio.
2. Gana la que **atiende a más personas**.
3. Si empatan, la de **menor TTFT p95** en ese nivel.
4. Si siguen empatadas (menos de 100 ms de diferencia, `DESEMPATE_MS`), **llama.cpp**: su imagen pesa ≈ 2.5 GB contra ≈ 10 de vLLM, arranca en segundos y es una pieza menos que actualizar.

Con una tarjeta de 4 GB no hay carrera: vLLM no arranca con el 4B (la cuenta de `pipeline/cupo.py` lo dice) y la estación 8 usa llama.cpp.

## Lo que el criterio no mide (y se dice en el informe)

- **La calidad**: los dos motores corren el mismo modelo (Qwen3-4B en 4 bits) y los dos aprobaron el examen de IA Privada 2 en la estación 5. Si en tu laptop uno no lo aprobó, ese motor queda fuera antes de empezar.
- **El calor**: estas cargas duran minutos. Lo que pasa a los 20 minutos es la estación 7.
- **A los demás estudiantes**: con 30 en el aula y una laptop que atiende a N, los otros 30 − N esperan su turno. Esa fila (y cómo se ve desde la Mac) es la estación 8.
