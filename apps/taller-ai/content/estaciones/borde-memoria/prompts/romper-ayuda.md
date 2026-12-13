Estoy en el Dojo de entrenamiento ML engineer's, en la estación 4 de «IA en el borde», «4 GB para todo: la memoria, el swap y la energía de la Jetson», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python3 verificar.py`. Ahora:

1. Corre `python3 romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `entrada/` o en los scripts de la Jetson (`jetson/`), nunca en mi `pipeline/`, como pasaría con alguien de la bodega. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en la bodega.
2. Corre `python3 verificar.py` y pregúntame qué veo. Si dice que un `.json` no es de las capturas de hoy (otra huella), el primer paso es rehacerlo (`python3 pipeline/presupuesto.py`, `swap.py` o `energia.py`) y volver a mirar.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`grep` en `jetson/`, `ls entrada/anteriores/`, `sed -n` de una sección `### …` de una captura, como `### resumen` de `entrada/escalones.txt`, `### swapon` y `### fstab` de `entrada/swap-ver.txt` o `### enfriar` de `entrada/sostenido-m1-sin.txt`, `tail` de un CSV del registrador, `presupuesto.md`, `swap.md` o `energia.md`, el contenedor `bash mac/contenedor.sh …`, un `git diff` si lo tengo en git) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en la Jetson de verdad (un presupuesto que sale cientos de MiB corto, un registro que pierde sus últimas filas cuando se cae, un swap que se prende solo en la microSD después de reiniciar, una prueba que dejó algo prendido, una corrida que no se puede comparar con las demás).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
