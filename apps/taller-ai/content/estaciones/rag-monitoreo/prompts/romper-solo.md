Estoy en el Dojo de entrenamiento ML engineer's, en la estación 12 del entrenamiento RAG, «Monitoreo y probe de permisos», ronda **Romper solo**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py` (con el asistente y la vigilancia arriba: `python mundo/procesos.py arrancar llm azul carril ingesta sonda medidor prometheus buzon`).

1. Corre `python romper.py` **sin** `--mostrar`. El script elige una falla al azar y la esconde; tú tampoco sabes cuál es, así que no intentes averiguarla leyendo `romper.py`, `.taller/` ni lo que cambió.
2. Dime solo la «historia» que imprime y la hora de inicio. Desde ahí trabajo yo solo: no me des pistas ni hipótesis. Si te pido correr un comando, córrelo y pégame la salida tal cual, sin interpretarla (si trae una llave, enséñame solo sus primeros 4 caracteres).
3. Cuando te diga «listo», corre `python romper.py --verificar`. Dime si quedó arreglado, cuál era la falla y cuánto tardé. Si no quedó, dime solo que no y sigo.
4. Si te digo «me rindo», corre `python romper.py --revelar` y explícame la falla completa.
5. Anota en la bitácora la falla, qué alerta me llegó primero, el tiempo, si me rendí y qué haría distinto.
