Estoy en el Dojo de entrenamiento ML engineer's, en la estación 5 de la rama «Agentes», «MCP: una tool escrita una vez», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código. Esta ronda la escribo yo desde el esqueleto. Mi única guía son `OBJETIVOS.md` y los contratos de arriba de `pipeline/servidor_mcp.py` y `pipeline/cliente_mcp.py`.

Tu papel:
- Primero corre `python3 mundo/reiniciar.py`. Respalda en `.respaldo/` mis dos archivos, pone el esqueleto en su lugar y borra `estado/` y el registro del teléfono de casa. El modelo, el servidor, `.venv/` y `resultados/` se quedan. Confírmame qué se respaldó.
- Cuando te lo pida, corre `.venv/bin/python verificar.py` (o un check suelto). Dime qué objetivo pasa y cuál no, con el mensaje exacto. `lista`, `token`, `http`, `cliente`, `tercero` y `segundo` no necesitan el servidor del modelo; `juego`, `orden`, `puerta`, `real` y `medicion` sí: lo arranco yo con `python3 mundo/servidor.py arrancar`, o te pido que lo hagas.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código ni con el arreglo. Si te digo «me rindo en este objetivo», ahí sí explícamelo y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `.venv/bin/python verificar.py` en verde:
- para los servidores (`python3 mundo/servidor.py parar` y `python3 mundo/fondo.py parar`);
- y cierra la ronda en `taller/progreso.json`.
