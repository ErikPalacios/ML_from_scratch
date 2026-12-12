Estoy en el Dojo de entrenamiento ML engineer's, en la estación 4 de «Tu GPU en casa», «Entrenar en tu GPU», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py` (con el venv activo). Ahora:

1. Corre `python romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `caso.env`, en los índices del dataset (`mundo/grocery/`), en una captura de `entrada/` o en `laptop/entrenar.sh`, nunca en mi `pipeline/`, como pasaría con alguien del laboratorio. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en el laboratorio.
2. Corre `python verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`grep` en `caso.env`, en `laptop/entrenar.sh` o en `mundo/grocery/train.txt`, `grep -A1 "^### windows" entrada/*.txt`, `ls entrada/anteriores/`, `cat modelo/labels.json`, `python pipeline/datos.py --imprime`, `python pipeline/exportar.py`, un `git diff` si lo tengo en git) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería de verdad (una época que muere a la mitad en la laptop, una Jetson que rechaza el ONNX, un modelo que dice Apple al ver un jugo).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python romper.py --restaurar`.
