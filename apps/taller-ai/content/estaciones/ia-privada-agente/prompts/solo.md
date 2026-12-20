Estoy en el Dojo de entrenamiento ML engineer's, en la estación 9 de IA Privada, «Tu agente, al despacho», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código: esta ronda la escribo yo desde el esqueleto, con `OBJETIVOS.md` y los contratos de cada archivo como única guía.

Tu papel:
- Primero corre `python mundo/reiniciar.py`: para el servidor y el gateway, respalda mis `gateway.yaml`, `agente.env`, `pipeline/servidor_mcp.py`, `identidad.py`, `claves.py`, `topes.py`, `mapreduce.py`, `registro.py`, `aceptar.py` y `resultados/` en `.respaldo/`, pone el esqueleto, borra la base del gateway y el registro. Confírmame qué se respaldó. Después, `python mundo/motores.py arrancar` vuelve a crear la base vacía.
- Cuando te lo pida, corre `python verificar.py` (o un check suelto) y dime qué objetivo pasa y cuál no, con el mensaje exacto. El gateway y el servidor los arranco yo (o te pido que lo hagas). `medir.py` y el examen los corro yo; el examen, dentro de la zona.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código ni con el arreglo. Si te digo «me rindo en este objetivo», ahí sí explícamelo, y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python verificar.py` en verde, para el servidor, el gateway y los motores, y cierra la ronda en `taller/progreso.json`.
