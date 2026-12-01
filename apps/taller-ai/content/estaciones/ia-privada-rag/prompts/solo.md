Estoy en el Dojo de entrenamiento ML engineer's, en la estación 5 de IA Privada, «Tu RAG, al despacho», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código: esta ronda la escribo yo desde el esqueleto, con `OBJETIVOS.md` y los contratos de cada archivo como única guía.

Tu papel:
- Primero corre `python mundo/reiniciar.py`: para la API y el gateway, respalda mis `gateway.env`, `gateway.yaml`, `rag.env`, `pipeline/claves.py`, `despacho.py`, `medir.py`, `inventario.py`, `respaldo.py` y `resultados/` en `.respaldo/`, pone el esqueleto y borra la base del gateway. Confírmame qué se respaldó. Después, `python mundo/motores.py arrancar` vuelve a crear la base vacía.
- Cuando te lo pida, corre `python verificar.py` (o un check suelto) y dime qué objetivo pasa y cuál no, con el mensaje exacto. El gateway y la API los arranco yo (o te pido que lo hagas). `medir.py` y el simulacro los corro yo, dentro de la zona.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código ni con el arreglo. Si te digo «me rindo en este objetivo», ahí sí explícamelo, y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python verificar.py` en verde, para la API, el gateway y los motores, y cierra la ronda en `taller/progreso.json`.
