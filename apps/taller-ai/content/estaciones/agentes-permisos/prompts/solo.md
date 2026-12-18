Estoy en el Dojo de entrenamiento ML engineer's, en la estación 4 de la rama «Agentes», «Permisos: permitir, preguntar, negar», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código. Esta ronda la escribo yo desde el esqueleto. Mi única guía son `OBJETIVOS.md` y los contratos de arriba de `pipeline/politica.py` y `pipeline/permisos.py`.

Tu papel:
- Primero corre `python3 mundo/reiniciar.py`. Respalda en `.respaldo/` mis dos archivos (y mi `interruptores.json`, si hay), pone el esqueleto en su lugar y borra `estado/` (la cola de acciones). El modelo, el servidor y `resultados/` se quedan. Confírmame qué se respaldó.
- Cuando te lo pida, corre `python3 verificar.py` (o un check suelto). Dime qué objetivo pasa y cuál no, con el mensaje exacto. `politica` y `veredictos` no necesitan servidor; casi todos los demás sí (el modelo de guion cuenta los tokens con el 4B): lo arranco yo con `python3 mundo/servidor.py arrancar`, o te pido que lo hagas.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código ni con el arreglo. Si te digo «me rindo en este objetivo», ahí sí explícamelo y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python3 verificar.py` en verde:
- para el servidor;
- y cierra la ronda en `taller/progreso.json`.
