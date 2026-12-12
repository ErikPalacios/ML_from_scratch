Estoy en el Dojo de entrenamiento ML engineer's, en la estación 3 de «Tu GPU en casa», «El presupuesto de VRAM», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py` (con el venv activo). Ahora:

1. Corre `python romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `entrada/`, en `caso.env` o en `laptop/medir.py`, nunca en mi `pipeline/`, como pasaría con alguien del laboratorio. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en el laboratorio.
2. Corre `python verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`grep` en `caso.env` o en `laptop/medir.py`, `grep -n "^### " entrada/medicion-cruda.txt`, `ls entrada/anteriores/`, `shasum -a 256 entrada/medicion-cruda.txt`, `python pipeline/presupuesto.py --muestra <ficha>`, `python pipeline/comparar.py --muestra <medición>`, un `git diff` si lo tengo en git) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en la laptop de verdad (un OOM a media noche en la estación 4, un servidor que atiende la mitad de lo que debería, un batch que ya no cabe).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python romper.py --restaurar`.
