Estoy en el Dojo de entrenamiento ML engineer's, en la estación 6 de la rama «Agentes», «La caja: correr lo que no escribiste», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Mi código pasa `.venv/bin/python verificar.py` con el registro y el 4B arriba (`python3 mundo/registro.py arrancar` y `python3 mundo/servidor.py arrancar`). Ahora:

1. Corre `.venv/bin/python romper.py --mostrar`, o `--mostrar --falla <id>` si te digo cuál.
   - El script agrega al final de `pipeline/caja.py` un bloque de «ajustes» de un compañero, con respaldo. El bloque se ve: lo que tengo que entender es por qué rompe.
   - **A mí no me digas cuál es.** Solo cuéntame la «historia»: qué notó alguien del equipo del agente de soporte del marketplace.
2. Corre `.venv/bin/python verificar.py` y pregúntame qué veo.
3. Guíame con preguntas, en este orden:
   - el síntoma;
   - las hipótesis (pídeme al menos dos);
   - el comando que confirma o descarta cada una;
   - el arreglo.

   Para confirmar tengo: el bloque al final del archivo, `.venv/bin/python verificar.py <check>`, `.venv/bin/python pared.py` (o una sonda suelta, como `pared.py internet socket`), `.venv/bin/python pipeline/conversar.py --mcp --caja --cliente cli-07 "…"` (con el 4B de verdad y la paquetería en la caja), `python3 mundo/telefono.py ver` (lo que la paquetería mandó a su casa), `python3 mundo/registro.py etiquetas` (a qué huella apunta cada etiqueta), y `docker ps --filter label=dojo=agentes-sandbox-caja` con `docker inspect` de una caja viva.

   Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `.venv/bin/python romper.py --verificar`. Ahí sí explícame:
   - qué era;
   - el concepto detrás;
   - y cómo se vería en el agente de soporte del marketplace de verdad: ≈ 150,000 conversaciones al día, ≈ 6 llamadas al modelo y ≈ 3.5 tool calls por conversación, el turno en ≤ 12 s (p95) y la primera respuesta en ≤ 4 s, ≈ 31 peticiones por segundo al modelo en el pico, y las cajas en los servidores de la empresa, junto a otros contenedores y a otros datos.
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `.venv/bin/python romper.py --restaurar`.
