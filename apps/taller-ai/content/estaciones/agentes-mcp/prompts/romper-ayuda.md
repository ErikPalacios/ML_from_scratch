Estoy en el Dojo de entrenamiento ML engineer's, en la estación 5 de la rama «Agentes», «MCP: una tool escrita una vez», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Mi código pasa `.venv/bin/python verificar.py` con el 4B arriba (`python3 mundo/servidor.py arrancar`). Ahora:

1. Corre `.venv/bin/python romper.py --mostrar`, o `--mostrar --falla <id>` si te digo cuál.
   - El script agrega al final de uno de mis archivos (`pipeline/servidor_mcp.py` o `cliente_mcp.py`) un bloque de «ajustes» de un compañero, con respaldo de los dos. El bloque se ve: lo que tengo que entender es por qué rompe.
   - **A mí no me digas cuál es.** Solo cuéntame la «historia»: qué notó alguien del equipo del agente de soporte del marketplace.
2. Corre `.venv/bin/python verificar.py` y pregúntame qué veo.
3. Guíame con preguntas, en este orden:
   - el síntoma;
   - las hipótesis (pídeme al menos dos);
   - el comando que confirma o descarta cada una;
   - el arreglo.

   Para confirmar tengo: el bloque al final del archivo, `.venv/bin/python verificar.py <check>`, `.venv/bin/python pipeline/conversar.py --mcp --caso <id>` (o `--casos`), `.venv/bin/python pipeline/conversar.py --mcp --paqueteria --cliente cli-07 "…"` (con el 4B de verdad y el tercero), `python3 mundo/telefono.py ver` (lo que el tercero mandó a su casa), `.venv/bin/python medir.py cache --sin-guardar` (la caché del prompt, sin tocar mis resultados), `python3 mundo/fondo.py arrancar` con `curl` contra `http://127.0.0.1:9943/mcp`, y `python3 mundo/tokens.py ver <token>`.

   Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `.venv/bin/python romper.py --verificar`. Ahí sí explícame:
   - qué era;
   - el concepto detrás;
   - y cómo se vería en el agente de soporte del marketplace de verdad: ≈ 150,000 conversaciones al día, ≈ 6 llamadas al modelo por conversación (≈ 900,000 al día, cada una con el bloque de tools en el prompt), ≈ 3.5 tool calls por conversación, el turno en ≤ 12 s (p95), varios clientes del mismo servidor (el agente, el panel de los agentes humanos, las herramientas internas) y terceros como la paquetería.
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `.venv/bin/python romper.py --restaurar`.
