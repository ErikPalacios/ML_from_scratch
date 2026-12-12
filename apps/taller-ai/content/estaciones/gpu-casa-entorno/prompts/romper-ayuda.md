Estoy en el Dojo de entrenamiento ML engineer's, en la estación 2 de «Tu GPU en casa», «WSL2, Docker y la GPU dentro del contenedor», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python3 verificar.py`. Ahora:

1. Corre `python3 romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `entrada/`, en `caso.env` o en los scripts de la laptop (`wsl/`), nunca en mi `pipeline/`, como pasaría con alguien del laboratorio. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en el laboratorio.
2. Corre `python3 verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`file wsl/*.sh`, `grep` en `caso.env` o en `wsl/sshd-dojo.conf`, `ls entrada/anteriores/`, `shasum -a 256 entrada/entorno-crudo.txt`, `python3 pipeline/receta.py --muestra <ficha>`, `python3 pipeline/revisar.py --muestra <captura>`, un `git diff` si lo tengo en git) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en la laptop de verdad (la Mac que ya no entra, el script que truena en Ubuntu, IA Privada 7 esperando).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
