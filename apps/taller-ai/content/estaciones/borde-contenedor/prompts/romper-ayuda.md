Estoy en el Dojo de entrenamiento ML engineer's, en la estación 5 de «IA en el borde», «Un contenedor ARM64: la banda en una imagen para la Jetson», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python3 verificar.py`. Ahora:

1. Corre `python3 romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en el Dockerfile, en los scripts de la Jetson (`jetson/`), en `caso.env` o en `entrada/`, nunca en mi `pipeline/`, como pasaría con alguien de la bodega. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en la bodega.
2. Corre `python3 verificar.py` y pregúntame qué veo. Si dice que un `.json` no es de las capturas de hoy, el primer paso es rehacerlo (`python3 pipeline/imagen.py`, `arranques.py` o `contenedor.py`) y volver a mirar.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`grep -n` en `imagen/Dockerfile`, `imagen/.dockerignore`, `jetson/` o `caso.env`, `ls entrada/anteriores/`, `sed -n` de una sección `### …` de una captura, como `### engine` de `entrada/arranque-2.txt` o `### dentro` de `entrada/sobrecosto.txt`, `python3 -m json.tool entrada/imagen.json`, `imagen.md`, `arranques.md` o `contenedor.md`, `docker history` de la imagen en mi Mac, un `git diff` si lo tengo en git) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en la Jetson de verdad (un engine que no carga cuando cambia TensorRT, una base que cambia sin avisar, un «exec format error», cada arranque construyendo minutos, el runtime de NVIDIA perdido, CUDA chocando con la que monta el runtime, la banda muerta por OOM a los segundos).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
