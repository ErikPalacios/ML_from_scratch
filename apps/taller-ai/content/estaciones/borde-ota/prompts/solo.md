Estoy en el Dojo de entrenamiento ML engineer's, en la estación 7 de «IA en el borde», «Actualizar en campo: el modelo nuevo, sin quedarse nunca sin modelo», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código: esta ronda la escribo yo desde el esqueleto, con `OBJETIVOS.md` y los contratos de cada función como única guía.

Tu papel:
- Primero corre `python3 mundo/reiniciar.py`: respalda mi `pipeline/` y lo que sale de él (`lazo.*`, `paquete.json`, `ota.md`, `decision.json`) en `.respaldo/` y pone el esqueleto. Confírmame qué se respaldó. Mis capturas de `entrada/`, `caso.env`, `entrada/criterio.json`, la imagen (`imagen/`) y los scripts de la Mac, la laptop y la Jetson no se tocan.
- Cuando te lo pida, corre `python3 verificar.py` (o un check suelto) y dime qué objetivo pasa y cuál no, con el mensaje exacto.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con código. Si te digo «me rindo en este objetivo», ahí sí explícamelo, y anótalo en la bitácora como pista usada.
- Cada número que me digas, con su origen: mi Mac, un contenedor de mi Mac (no es la Jetson), mi Jetson, mi laptop o una muestra.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python3 verificar.py` en verde, cierra la ronda en `taller/progreso.json`.
