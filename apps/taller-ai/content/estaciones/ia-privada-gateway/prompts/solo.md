Estoy en el Dojo de entrenamiento ML engineer's, en la estación 4 de IA Privada, «Gateway de modelos», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código: esta ronda la escribo yo desde el esqueleto, con `OBJETIVOS.md` y los contratos de cada archivo como única guía.

Tu papel:
- Primero corre `python mundo/reiniciar.py`: para el gateway, respalda mis `gateway.env`, `config.yaml`, `cuota.env`, `webui.env`, `claves.local.json`, `pipeline/` y `resultados/` en `.respaldo/`, pone el esqueleto y borra la base del gateway. Confírmame qué se respaldó. Después, `python mundo/motores.py arrancar` vuelve a crear la base vacía.
- Cuando te lo pida, corre `python verificar.py` (o un check suelto) y dime qué objetivo pasa y cuál no, con el mensaje exacto. El gateway lo arranco yo con `python mundo/gateway.py arrancar` (o te pido que lo hagas). Las pruebas de reparto (`python pipeline/reparto.py`, ≈ 5 min cada una) y el simulacro las corro yo.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código ni con el arreglo. Si te digo «me rindo en este objetivo», ahí sí explícamelo, y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python verificar.py` en verde, para el gateway y los motores y cierra la ronda en `taller/progreso.json`.
