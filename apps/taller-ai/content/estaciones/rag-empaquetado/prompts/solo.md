Estoy en el Dojo de entrenamiento ML engineer's, en la estación 10 del entrenamiento RAG, «Empaquetado (Docker)», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código: esta ronda la escribo yo desde el esqueleto, con `OBJETIVOS.md` y los contratos de cada archivo como única guía.

Tu papel:
- Primero corre `python mundo/reiniciar.py`: baja la pila (`docker compose down -v`: se borra el volumen del índice), respalda mis cinco archivos (`Dockerfile`, `.dockerignore`, `compose.yaml`, `pipeline/indexar.py` y `pipeline/listo.py`) en `.respaldo/`, pone el esqueleto en su lugar y vuelve a crear el mundo el 23 a las 16:00 (se borran `corridas/`, `indices/` y `cache/`; los modelos y las imágenes de Docker se quedan). Confírmame qué se borró.
- Cuando te lo pida, corre `python verificar.py` (o un check suelto) y dime qué objetivo pasa y cuál no, con el mensaje exacto. También puedes correr lo que solo lee (`docker compose ps`, `docker compose logs`, `docker compose config`) si te lo pido, y pegarme la salida tal cual.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código ni con el arreglo. Si te digo «me rindo en este objetivo», ahí sí explícamelo, y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python verificar.py` en verde, cierra la ronda en `taller/progreso.json`.
