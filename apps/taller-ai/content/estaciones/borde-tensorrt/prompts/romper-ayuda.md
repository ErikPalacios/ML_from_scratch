Estoy en el Dojo de entrenamiento ML engineer's, en la estación 2 de «IA en el borde», «Del modelo al borde: la ResNet-50 compilada con TensorRT en la Jetson», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python3 verificar.py`. Ahora:

1. Corre `python3 romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `entrada/`, en `caso.env` o en los scripts de la Jetson (`jetson/`), nunca en mi `pipeline/`, como pasaría con alguien de la bodega. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en la bodega.
2. Corre `python3 verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`grep` en `caso.env` o en `jetson/`, `shasum -a 256` contra la estación 4 o contra `export.json`, `ls entrada/anteriores/`, `grep "NV Power Mode"` en una captura, `sed -n` de una sección `### …`, el contenedor `bash mac/contenedor.sh …` o `python:3.6-slim`, un `git diff` si lo tengo en git) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en la Jetson de verdad (el builder que muere sin memoria, un engine que no se puede compilar, la exactitud que cae sin ningún error, el script que truena en Python 3.6, una tabla que mezcla modos de energía).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
