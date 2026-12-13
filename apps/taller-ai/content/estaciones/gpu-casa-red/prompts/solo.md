Estoy en el Dojo de entrenamiento ML engineer's, en la estación 8 de «Tu GPU en casa», «Tu GPU para toda la casa», ronda **Construir solo**.

Lee `CLAUDE.md` y `CRITERIO.md`. **No leas `GUION.md`** y no me des código: esta ronda la escribo yo desde el esqueleto, con `OBJETIVOS.md` y los contratos de cada archivo como única guía.

Tu papel:
- Primero corre `python3 mundo/reiniciar.py`. Respalda en `.respaldo/` mi `pipeline/`, `plan.*`, `puertas.*`, `arranque.*`, `informe.*` y `casa/casa.env`, y pone el esqueleto. Confírmame qué se respaldó. Esto no se toca: lo de la laptop en `entrada/`, mis llaves en `secretos/`, mi ensayo en `corridas/`, el GGUF de `modelos/`, `caso.env`, `CRITERIO.md` y los scripts. La casa en la laptop sigue arriba.
- Cuando te lo pida, corre `python3 verificar.py` (o un check suelto) y dime qué objetivo pasa y cuál no, con el mensaje exacto.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con código. Si te digo «me rindo en este objetivo», ahí sí explícamelo, y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python3 verificar.py` en verde, cierra la ronda en `taller/progreso.json`.
