Estoy en el Dojo de entrenamiento ML engineer's, en la estación 12 del entrenamiento RAG, «Monitoreo y probe de permisos», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py` (con el asistente y la vigilancia arriba: `python mundo/procesos.py arrancar llm azul carril ingesta sonda medidor prometheus buzon`). Ahora:

1. Corre `python romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `config.yaml`, en el directorio, en la llave de una fuente o en `prometheus.yml`, nunca en mis seis archivos, y te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué pasó en la empresa.
2. Pídeme que mire el buzón (`python mundo/buzon.py leer`). El primer síntoma casi siempre es una alerta, y tarda entre unos segundos y tres minutos en llegar. Pregúntame qué dice y qué **no** dice.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`python mundo/procesos.py estado`, `cat vigilancia/sonda.json`, `cat indices/ingesta.json`, `python pipeline/medidor.py`, `python pipeline/carril.py --estado`, `curl -s 127.0.0.1:9932/metrics`, una consulta en http://127.0.0.1:9935, `python verificar.py <check>`) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala. Nunca imprimas una llave completa.
4. Cuando lo arregle, corre `python romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás, por qué sonó esa alerta y no otra, y cómo se vería en C11 de verdad (≈ 7.5 millones de chunks, 25,000 preguntas al día, Alertmanager que llama a quien está de turno y un plazo de 5 minutos para quitar un permiso).
5. Anota en la bitácora la falla, cuánto tardó en llegar el aviso, cuánto tardé yo, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python romper.py --restaurar`.
