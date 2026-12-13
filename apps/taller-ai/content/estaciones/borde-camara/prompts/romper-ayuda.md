Estoy en el Dojo de entrenamiento ML engineer's, en la estación 3 de «IA en el borde», «La cámara en tiempo real: de la IMX219 al veredicto, cuadro por cuadro», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python3 verificar.py`. Ahora:

1. Corre `python3 romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `entrada/`, en `caso.env` o en los scripts de la Jetson (`jetson/`), nunca en mi `pipeline/`, como pasaría con alguien de la bodega. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en la bodega.
2. Corre `python3 verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`grep` en `caso.env` o en `jetson/`, `ls entrada/anteriores/`, `sed -n` de una sección `### …` de una captura, como `### gst`, `### nvargus` o `### engine`, `grep "^[0-9]*,[0-9.]*,26," entrada/correr-video-cpu.txt` para los cuadros de un producto, `veredictos.md` o `tiempos.md`, `shasum -a 256`, el contenedor `bash mac/contenedor.sh …`, un `git diff` si lo tengo en git) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en la Jetson de verdad (la exactitud que cae sin ningún error, un veredicto que llega cada vez más tarde, la cámara que no abre porque otro proceso la tiene, un modo que el sensor no da, productos equivocados que pasan, capturas de otro engine).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
