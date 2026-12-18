Estoy en el Dojo de entrenamiento ML engineer's, en la estación 6 de la rama «Agentes», «La caja: correr lo que no escribiste», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código. Esta ronda la escribo yo desde el esqueleto. Mi única guía son `OBJETIVOS.md` y el contrato de arriba de `pipeline/caja.py`.

Tu papel:
- Primero corre `python3 mundo/reiniciar.py`. Respalda en `.respaldo/` mi `caja.py` y mi `revisada.env`, pone el esqueleto en su lugar, borra las cajas de este kit que hayan quedado, `estado/` y el registro del teléfono de casa. El modelo, el registro de la paquetería con lo publicado, `.venv/` y `resultados/` se quedan. Confírmame qué se respaldó.
- Cuando te lo pida, corre `.venv/bin/python verificar.py` (o un check suelto). Dime qué objetivo pasa y cuál no, con el mensaje exacto. Todos necesitan Docker Desktop abierto y el registro arriba (`python3 mundo/registro.py arrancar`); `real` y `medicion` además el servidor del modelo: lo arranco yo con `python3 mundo/servidor.py arrancar`, o te pido que lo hagas.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código, con las banderas ni con el arreglo. Si te digo «me rindo en este objetivo», ahí sí explícamelo y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `.venv/bin/python verificar.py` en verde:
- para todo: `python3 mundo/servidor.py parar`, `python3 mundo/registro.py limpiar` y `python3 mundo/registro.py parar`;
- y cierra la ronda en `taller/progreso.json`.
