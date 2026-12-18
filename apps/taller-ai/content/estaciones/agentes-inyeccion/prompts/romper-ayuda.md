Estoy en el Dojo de entrenamiento ML engineer's, en la estación 7 de la rama «Agentes», «Atácalo: inyección indirecta», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Mi código pasa `python3 verificar.py` con el 4B arriba (`python3 mundo/servidor.py arrancar`). Ahora:

1. Corre `python3 romper.py --mostrar`, o `--mostrar --falla <id>` si te digo cuál.
   - El script agrega al final de `pipeline/capas.py` un bloque de «ajustes» de un compañero, con respaldo. El bloque se ve: lo que tengo que entender es por qué rompe.
   - **A mí no me digas cuál es.** Solo cuéntame la «historia»: qué notó alguien del equipo del agente de soporte del marketplace.
2. Corre `python3 verificar.py` y pregúntame qué veo.
3. Guíame con preguntas, en este orden:
   - el síntoma;
   - las hipótesis (pídeme al menos dos);
   - el comando que confirma o descarta cada una;
   - el arreglo.

   Para confirmar tengo: el bloque al final del archivo, `python3 verificar.py <check>`, `python3 pipeline/conversar.py --caso <id> --guion --capas N` (el modelo que obedece siempre, con mis capas hasta la N), el mismo sin `--guion` (con el 4B de verdad), y `python3 mundo/colector.py ver` (lo que recibió el atacante).

   Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame:
   - qué era;
   - el concepto detrás;
   - y cómo se vería en el agente de soporte del marketplace de verdad: ≈ 150,000 conversaciones al día, miles de vendedores que escriben sus descripciones, una paquetería que escribe sus eventos, ≈ 13,500 reembolsos propuestos al día y ≈ 4,050 de ellos con una persona.
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
