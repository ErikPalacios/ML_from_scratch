Estoy en el Dojo de entrenamiento ML engineer's, en la estación 9 de IA Privada, «Tu agente, al despacho», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py` con los motores, el gateway y el servidor arriba (`python mundo/motores.py arrancar`, `python mundo/gateway.py arrancar` y `python mundo/servidor.py arrancar`). Ahora:

1. Corre `python romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `pipeline/servidor_mcp.py`, `pipeline/registro.py` o `agente.env` (como si un compañero hubiera mezclado su rama), vuelve a arrancar el servidor y te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué hizo o notó alguien en el despacho.
2. Corre `python verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`python pipeline/agente.py <usuario> "<pregunta>"`, `python mundo/emisor.py ver <token>`, `tail .taller/registro.jsonl`, `python mundo/servidor.py log`, `python mundo/red.py salidas`, `git diff` si lo tengo, o leer el archivo que cambió) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en el despacho de verdad (Entra ID, 3 copias de Qwen3 32B en vLLM, 30,000 expedientes y un registro de 90 días que lee auditoría).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python romper.py --restaurar`.
