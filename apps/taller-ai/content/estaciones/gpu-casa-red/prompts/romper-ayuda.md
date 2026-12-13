Estoy en el Dojo de entrenamiento ML engineer's, en la estación 8 de «Tu GPU en casa», «Tu GPU para toda la casa», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python3 verificar.py`. Ahora:

1. Corre `python3 romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla como pasaría en una casa de verdad. Puede caer en `caso.env`, en `windows/red.ps1`, en `windows/arranque.ps1`, en `mac/traer.sh` o en `entrada/apagon/`. Nunca toca mi `pipeline/` ni la laptop. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en la casa.
2. Corre `python3 verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una → el arreglo. Comandos que sirven para confirmar:
   - `grep` en `caso.env`, `CRITERIO.md` o los scripts;
   - `cat casa/casa.env` después de `python3 pipeline/plan.py`;
   - `grep criterio_sha256 entrada/apagon/mac.txt`;
   - `grep windows-arranco entrada/apagon/laptop.txt`;
   - `ls entrada/anteriores/` o `ls secretos/`;
   - un `git diff`, si lo tengo en git.

   Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería de verdad. Por ejemplo:
   - la GPU que cualquiera de la casa usa sin llave;
   - una laptop que abre sus puertas en el café;
   - una tarea que «corre» y Ubuntu que nunca arranca;
   - la llave maestra en un respaldo de la Mac;
   - un criterio que deja pasar lo que ya querías;
   - una línea de tiempo que no pasó.
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
