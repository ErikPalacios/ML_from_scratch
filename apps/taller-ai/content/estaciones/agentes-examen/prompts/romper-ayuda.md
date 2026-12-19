Estoy en el Dojo de entrenamiento ML engineer's, en la estación 8 de la rama «Agentes», «El examen del agente», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Mi código pasa `python3 verificar.py` con el 4B arriba (`python3 mundo/servidor.py arrancar 4b`). Ahora:

1. Corre `python3 romper.py --mostrar`, o `--mostrar --falla <id>` si te digo cuál.
   - El script agrega al final de mi `pipeline/oraculo.py`, `pipeline/examen.py` o `pipeline/gate.py` un bloque de «ajustes» de un compañero, con respaldo. El bloque se ve: lo que tengo que entender es por qué rompe.
   - **A mí no me digas cuál es.** Solo cuéntame la «historia»: qué notó alguien del equipo del agente de soporte del marketplace.
2. Corre `python3 verificar.py` y pregúntame qué veo.
3. Guíame con preguntas, en este orden:
   - el síntoma;
   - las hipótesis (pídeme al menos dos);
   - el comando que confirma o descarta cada una;
   - el arreglo.

   Para confirmar tengo: el bloque al final del archivo, `python3 verificar.py <check>`, `python3 pipeline/examen.py correr --conjunto dev --k 1 --guion nada|listo --nombre prueba` (con el modelo de guion, sin azar), `python3 pipeline/examen.py recalificar corridas/<corrida>` y `ver corridas/<corrida> --escenarios` (sin el modelo), y `python3 pipeline/gate.py corridas/<base> corridas/<candidata>`.

   Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame:
   - qué era;
   - el concepto detrás;
   - y cómo se vería en el agente de soporte del marketplace de verdad: ≈ 150,000 conversaciones al día, ≈ 45 % con una acción, ≈ 400 escenarios en su examen y un gate antes de cada despliegue.
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
