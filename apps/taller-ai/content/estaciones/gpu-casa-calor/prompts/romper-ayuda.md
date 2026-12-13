Estoy en el Dojo de entrenamiento ML engineer's, en la estación 7 de «Tu GPU en casa», «Calor y throttling», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python3 verificar.py`. Ahora:

1. Corre `python3 romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `caso.env`, en `entrada/ventilada/registro.txt` o en un script (`laptop/registrador.sh`, `mac/calor.sh`, `windows/pl.ps1`), nunca en mi `pipeline/`, como pasaría con alguien del laboratorio. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en el laboratorio.
2. Corre `python3 verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`grep` en `caso.env`, `CRITERIO.md` o los scripts, `head -n 1 entrada/*/registro.txt`, `grep -h criterio_sha256 entrada/*/carga.json`, `ls entrada/anteriores/`, `python3 pipeline/curva.py`, un `git diff` si lo tengo en git) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería de verdad (una curva sin la utilización, un `pl.txt` que dice que todo salió bien, una curva perfecta que no dice nada, un criterio que deja pasar lo que ya querías, una laptop ventilada que «no mejora», un minuto 1 que no es el minuto 1).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
