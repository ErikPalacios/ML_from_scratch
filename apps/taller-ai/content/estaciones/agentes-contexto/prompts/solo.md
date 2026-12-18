Estoy en el Dojo de entrenamiento ML engineer's, en la estación 3 de la rama «Agentes», «Contexto y memoria», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código. Esta ronda la escribo yo desde el esqueleto. Mi única guía son `OBJETIVOS.md` y los contratos de arriba de `pipeline/contexto.py`, `registro.py` y `memoria.py`.

Tu papel:
- Primero corre `python3 mundo/reiniciar.py`. Respalda en `.respaldo/` mis tres archivos, pone el esqueleto en su lugar y borra `estado/` (el registro y la memoria del agente). El modelo, el servidor y `resultados/` se quedan. Confírmame qué se respaldó.
- Cuando te lo pida, corre `python3 verificar.py` (o un check suelto). Dime qué objetivo pasa y cuál no, con el mensaje exacto. Casi todos los checks necesitan el 4B arriba (el modelo de guion cuenta los tokens con él): lo arranco yo con `python3 mundo/servidor.py arrancar`, o te pido que lo hagas.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código ni con el arreglo. Si te digo «me rindo en este objetivo», ahí sí explícamelo y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python3 verificar.py` en verde:
- para el servidor;
- y cierra la ronda en `taller/progreso.json`.
