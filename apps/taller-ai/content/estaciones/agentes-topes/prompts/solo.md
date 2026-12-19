Estoy en el Dojo de entrenamiento ML engineer's, en la estación 9 de la rama «Agentes», «Topes, costo y trazas», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código. Esta ronda la escribo yo desde el esqueleto. Mi única guía son `OBJETIVOS.md` y los contratos de arriba de `pipeline/topes.py`, `costo.py`, `trazas.py` y `metricas.py`.

Tu papel:
- Primero corre `python3 mundo/reiniciar.py`. Respalda en `.respaldo/` mis `topes.py`, `costo.py`, `trazas.py`, `metricas.py`, `alertas.yml` y `pruebas.yml`, pone el esqueleto en su lugar y borra `estado/`. Los modelos, `corridas/` y `resultados/` se quedan. Confírmame qué se respaldó.
- Cuando te lo pida, corre `python3 verificar.py` (o un check suelto). Dime qué objetivo pasa y cuál no, con el mensaje exacto. Casi todos necesitan el servidor del modelo arriba (el modelo de guion le pide que cuente tokens): lo arranco yo con `python3 mundo/servidor.py arrancar 4b`, o te pido que lo hagas.
- Además de los objetivos, en esta ronda escribo **una alerta mía** que no esté en `alertas.yml` (por ejemplo, de los hand-offs o de las tool calls con error), con su prueba de que dispara y de que no. Ayúdame a correr `promtool test rules`, no a escribirla.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código ni con el arreglo. Si te digo «me rindo en este objetivo», ahí sí explícamelo y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python3 verificar.py` en verde: `python3 mundo/servidor.py parar`, y cierra la ronda en `taller/progreso.json`.
