Estoy en el Dojo de entrenamiento ML engineer's, en la estación 6 de IA Privada, «El gate, con el modelo propio», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código: esta ronda la escribo yo desde el esqueleto, con `OBJETIVOS.md` y los contratos de cada archivo como única guía.

Tu papel:
- Primero corre `python mundo/reiniciar.py`: para la API y el gateway, borra la clave «juez» del gateway, respalda mis `gateway.yaml`, `config.yaml`, `juez.env`, `pipeline/clave_juez.py`, `juez_despacho.py`, `guardas_red.py`, `reglas_despacho.py` y mis corridas en `.respaldo/`, pone el esqueleto y deja en `corridas/` solo `rag9`. Confírmame qué se respaldó. Después, `python mundo/gateway.py arrancar` y `python mundo/api.py arrancar` (el gateway, todavía sin juez).
- Cuando te lo pida, corre `python verificar.py` (o un check suelto) y dime qué objetivo pasa y cuál no, con el mensaje exacto. Calibrar, recalificar y el examen los corro yo, dentro de la zona.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código ni con el arreglo. Si te digo «me rindo en este objetivo», ahí sí explícamelo, y anótalo en la bitácora como pista usada.
- Si el juez no llega al tope, no me sugieras mover `juez.falso_pase_max`; si el examen bloquea, no me sugieras aflojar una regla.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python verificar.py` en verde, para la API, el gateway y los motores, y cierra la ronda en `taller/progreso.json`.
