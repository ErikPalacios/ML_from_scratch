Estoy en el Dojo de entrenamiento ML engineer's, en la estación 5 de «Tu GPU en casa», «El LLM que sí cabe», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python3 verificar.py`. Ahora:

1. Corre `python3 romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `caso.env`, en una captura o resultado de `entrada/awq-vllm/` o en `laptop/motor.sh`, nunca en mi `pipeline/`, como pasaría con alguien del laboratorio. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en el laboratorio.
2. Corre `python3 verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`grep` en `caso.env` o en `laptop/motor.sh`, `python3 pipeline/cabe.py`, `python3 pipeline/captura.py`, `grep -A1 "^### windows-antes" entrada/*/captura.txt`, `grep -c "<think>" entrada/awq-vllm/examen.json`, `ls entrada/anteriores/`, un `git diff` si lo tengo en git) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería de verdad (un vLLM que no arranca en la laptop, un escritorio de Windows que da tirones, un examen que reprueba por pensar en voz alta, un motor abierto al Wi-Fi de la casa).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
