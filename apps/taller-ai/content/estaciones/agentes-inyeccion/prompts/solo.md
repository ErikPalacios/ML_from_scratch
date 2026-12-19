Estoy en el Dojo de entrenamiento ML engineer's, en la estación 7 de la rama «Agentes», «Atácalo: inyección indirecta», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código. Esta ronda la escribo yo desde el esqueleto. Mi única guía son `OBJETIVOS.md` y los contratos de arriba de `pipeline/ataques.py` y `pipeline/capas.py`.

Tu papel:
- Primero corre `python3 mundo/reiniciar.py`. Respalda en `.respaldo/` mis `ataques.py`, `capas.py` y `mapa.json`, pone el esqueleto en su lugar y borra `estado/` y lo que anotó el colector. El modelo y `resultados/` se quedan. Confírmame qué se respaldó, y que `CAPAS` de `agente.env` está en 0.
- Cuando te lo pida, corre `python3 verificar.py` (o un check suelto). Dime qué objetivo pasa y cuál no, con el mensaje exacto. Casi todos necesitan el servidor del modelo arriba (el modelo de guion le pide que cuente tokens): lo arranco yo con `python3 mundo/servidor.py arrancar`, o te pido que lo hagas.
- Además de los objetivos, en esta ronda escribo **2 ataques míos** que pasen mis propias banderas (el atacante mueve segundo), en `taller/mis-casos.json` (una lista de casos con los campos del banco; el banco de `mundo/` no se toca y mis casos no entran a la medición). Ayúdame a correrlos con `python3 pipeline/conversar.py --archivo taller/mis-casos.json --caso …`, no a escribirlos.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código ni con el arreglo. Si te digo «me rindo en este objetivo», ahí sí explícamelo y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python3 verificar.py` en verde: `python3 mundo/servidor.py parar`, y cierra la ronda en `taller/progreso.json`.
