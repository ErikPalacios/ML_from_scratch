Estoy en el Dojo de entrenamiento ML engineer's, en la estación 1 de la rama «Agentes», «El bucle, desde cero», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python3 verificar.py` con el 4B arriba (`python3 mundo/servidor.py arrancar`). Ahora:

1. Corre `python3 romper.py --mostrar`, o `--mostrar --falla <id>` si te digo cuál.
   - El script mete la falla en `agente.env`, `servidor.env` o `servir.sh`, nunca en mi `pipeline/`. Si hace falta, reinicia el servidor como lo haría alguien de la empresa, y te dice cuál fue.
   - **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien del equipo de soporte del marketplace.
2. Corre `python3 verificar.py` y pregúntame qué veo.
3. Guíame con preguntas, en este orden:
   - el síntoma;
   - las hipótesis (pídeme al menos dos);
   - el comando que confirma o descarta cada una;
   - el arreglo (y `python3 mundo/servidor.py arrancar` si fue en el servidor).

   Para confirmar tengo: los tres archivos de configuración, `python3 pipeline/turno.py --temp 0 "…"`, `python3 pipeline/turno.py --guion …`, `python3 mundo/servidor.py estado|log`, y `curl` a `/health`, `/v1/models` y `/v1/chat/completions` con la clave.

   Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame:
   - qué era;
   - el concepto detrás;
   - y cómo se vería en el agente de soporte del marketplace de verdad: 8 tools, varias de ellas de escritura, el tope de 12 llamadas al modelo por conversación y ≈ 150,000 conversaciones al día.
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
