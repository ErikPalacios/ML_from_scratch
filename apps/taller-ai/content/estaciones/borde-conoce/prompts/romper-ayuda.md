Estoy en el Dojo de entrenamiento ML engineer's, en la estación 1 de «IA en el borde», «Conoce la caja: la Jetson Nano, lista para trabajar», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python3 verificar.py`. Ahora:

1. Corre `python3 romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `entrada/`, en `caso.env` o en los scripts de la Jetson y de la Mac (`jetson/`, `mac/`), nunca en mi `pipeline/`, como pasaría con alguien de la bodega. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en la bodega.
2. Corre `python3 verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`grep` en `caso.env`, en `jetson/sshd-dojo.conf` o en `mac/grabar-sd.sh`, `ls entrada/anteriores/`, `shasum -a 256 entrada/jetson-crudo.txt`, `python3 pipeline/ficha.py --muestra <captura>`, `python3 pipeline/tegra.py --muestra <captura>`, el contenedor `python:3.6-slim`, un `git diff` si lo tengo en git) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en la Jetson de verdad (el script que truena en Python 3.6, la Jetson que se reinicia con la carga, la microSD equivocada, alguien entrando con jetbot/jetbot).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
