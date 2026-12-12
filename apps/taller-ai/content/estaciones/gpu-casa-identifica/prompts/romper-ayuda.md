Estoy en el Dojo de entrenamiento ML engineer's, en la estación 1 de «Tu GPU en casa», «¿Qué GPU tengo y cuánto me cabe?», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py`. Ahora:

1. Corre `python romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en la captura de `entrada/`, en `caso.env` o en `equipo.schema.json`, nunca en mi `pipeline/`, como pasaría con alguien del laboratorio. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en el laboratorio.
2. Corre `python verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`xxd entrada/equipo-crudo.txt | head -2`, `shasum -a 256 entrada/equipo-crudo.txt`, `ls entrada/anteriores/`, `grep` en `caso.env`, `python pipeline/predecir.py --muestra <muestra>`, un `git diff` si lo tengo en git) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en el laboratorio de verdad (la laptop del profesor, la estación 2 esperando).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python romper.py --restaurar`.
