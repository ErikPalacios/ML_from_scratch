Estoy en el Dojo de entrenamiento ML engineer's, en la estación 7 de IA Privada, «Observabilidad y fallas», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código ni configuración: esta ronda la escribo yo desde el esqueleto, con `OBJETIVOS.md` y los contratos de cada archivo como única guía.

Tu papel:
- Primero, con el despacho arriba (`python mundo/despacho.py arrancar`), corre `python mundo/reiniciar.py`: respalda mis `observabilidad/*.yml`, `gateway.yaml`, `gpu.env`, `pipeline/` y `resultados/` en `.respaldo/`, pone el esqueleto y lo lleva a lo que corre. Confírmame qué se respaldó.
- Cuando te lo pida, corre `python verificar.py` (o un check suelto) y dime qué objetivo pasa y cuál no, con el mensaje exacto. Lo que cambia algo (`python mundo/recargar.py`, `python mundo/gateway.py arrancar`, el simulacro, ≈ 10 min) lo corro yo, o te pido que lo hagas.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con la regla, el YAML ni el código. Si te digo «me rindo en este objetivo», ahí sí explícamelo, y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python verificar.py` en verde, para el despacho y cierra la ronda en `taller/progreso.json`.
