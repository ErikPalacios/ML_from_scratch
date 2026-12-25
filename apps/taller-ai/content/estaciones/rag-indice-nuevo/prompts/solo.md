Estoy en el Dojo de entrenamiento ML engineer's, en la estación 11 del entrenamiento RAG, «Índice nuevo sin cortes», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código: esta ronda la escribo yo desde el esqueleto, con `OBJETIVOS.md` y los contratos de cada archivo como única guía.

Tu papel:
- Primero corre `python mundo/reiniciar.py`: para los procesos de esta carpeta, respalda mis cinco archivos (`pipeline/carril.py`, `candidato.py`, `vivo.py`, `sombra.py` y `publicar.py`) en `.respaldo/`, pone el esqueleto en su lugar y vuelve a crear el mundo el 24 a las 17:00 (se borran `indices/`, `cache/`, `corridas/` y `sombra/`; los modelos se quedan). Confírmame qué se borró.
- Cuando te lo pida, corre `python verificar.py` (o un check suelto) y dime qué objetivo pasa y cuál no, con el mensaje exacto. También puedes correr lo que solo lee (`python mundo/procesos.py estado` o `log`, `python pipeline/carril.py --estado`, `curl` a `/listo`) si te lo pido, y pegarme la salida tal cual.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código ni con el arreglo. Si te digo «me rindo en este objetivo», ahí sí explícamelo, y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python verificar.py` en verde, para los procesos con `python mundo/procesos.py parar` y cierra la ronda en `taller/progreso.json`.
