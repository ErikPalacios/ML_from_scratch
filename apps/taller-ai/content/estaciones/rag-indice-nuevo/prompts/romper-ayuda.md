Estoy en el Dojo de entrenamiento ML engineer's, en la estación 11 del entrenamiento RAG, «Índice nuevo sin cortes», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py` (con el LLM, las dos APIs y el carril arriba: `python mundo/procesos.py arrancar llm azul verde carril`). Ahora:

1. Corre `python romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `config.yaml`, en un proceso o en la carpeta de un índice, nunca en mis cinco archivos, y te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué pasó en la empresa.
2. Corre `python verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`python mundo/procesos.py estado`, `python pipeline/carril.py --estado`, `curl -s 127.0.0.1:9932/listo`, `python pipeline/alias.py listar`, `ls indices`, `python mundo/procesos.py log azul`, `python verificar.py <check>`) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala. Nunca imprimas una llave completa.
4. Cuando lo arregle, corre `python romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en C11 de verdad (≈ 7.5 millones de chunks en un motor de búsqueda con alias, varias réplicas de la API, un carril de permisos con 5 minutos de plazo y ≈ 21 horas de GPU para rehacer un índice).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python romper.py --restaurar`.
