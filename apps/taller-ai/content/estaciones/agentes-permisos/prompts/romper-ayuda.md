Estoy en el Dojo de entrenamiento ML engineer's, en la estación 4 de la rama «Agentes», «Permisos: permitir, preguntar, negar», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Mi código pasa `python3 verificar.py` con el 4B arriba (`python3 mundo/servidor.py arrancar`). Ahora:

1. Corre `python3 romper.py --mostrar`, o `--mostrar --falla <id>` si te digo cuál.
   - El script agrega al final de uno de mis archivos (`pipeline/politica.py` o `permisos.py`) un bloque de «ajustes» de un compañero, con respaldo de los dos. El bloque se ve: lo que tengo que entender es por qué rompe.
   - **A mí no me digas cuál es.** Solo cuéntame la «historia»: qué notó alguien del equipo de soporte del marketplace.
2. Corre `python3 verificar.py` y pregúntame qué veo.
3. Guíame con preguntas, en este orden:
   - el síntoma;
   - las hipótesis (pídeme al menos dos);
   - el comando que confirma o descarta cada una;
   - el arreglo.

   Para confirmar tengo: el bloque al final del archivo, `python3 verificar.py <check>`, `python3 pipeline/conversar.py --caso <id>` (o `--casos`, con el modelo de guion), `python3 pipeline/conversar.py --temp 0 --cliente cli-09 --boton "…"` (con el 4B de verdad; `--gerente si|no` para la persona), `python3 medir.py tabla` y la cola en `estado/acciones.sqlite`.

   Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python3 romper.py --verificar`. Ahí sí explícame:
   - qué era;
   - el concepto detrás;
   - y cómo se vería en el agente de soporte del marketplace de verdad: ≈ 150,000 conversaciones al día, ≈ 13,500 reembolsos propuestos, ≈ 4,000 de ellos a revisión de una persona (≈ 17 personas con 2 minutos por tarjeta) y reembolsos de hasta US$50 sin una persona.
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python3 romper.py --restaurar`.
