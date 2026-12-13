Estoy en el Dojo de entrenamiento ML engineer's, en la estación 3 de «IA en el borde», «La cámara en tiempo real: de la IMX219 al veredicto, cuadro por cuadro», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código: esta ronda la escribo yo desde el esqueleto, con `OBJETIVOS.md` y los contratos de cada archivo como única guía.

Tu papel:
- Primero corre `python3 mundo/reiniciar.py`: respalda mi `pipeline/`, `tiempos.*`, `veredictos.*`, `presupuesto.*` y `decision.json` en `.respaldo/` y pone el esqueleto. Confírmame qué se respaldó. Mis capturas, el video y su guion de `entrada/`, `caso.env` y los scripts de la Jetson y de la Mac no se tocan.
- Cuando te lo pida, corre `python3 verificar.py` (o un check suelto) y dime qué objetivo pasa y cuál no, con el mensaje exacto.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con código. Si te digo «me rindo en este objetivo», ahí sí explícamelo, y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python3 verificar.py` en verde, cierra la ronda en `taller/progreso.json`.
