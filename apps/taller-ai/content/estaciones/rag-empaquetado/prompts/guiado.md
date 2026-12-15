Estoy en el Dojo de entrenamiento ML engineer's, en la estación 10 del entrenamiento RAG, «Empaquetado (Docker)», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a escribir juntos, siguiendo los pasos 0 a 5 de `GUION.md`, el empaque del asistente: la imagen de la API (`Dockerfile` y `.dockerignore`), el trabajo que construye el índice en un volumen (`pipeline/indexar.py`), el LLM en su contenedor con un límite de memoria que sale de una cuenta, lo que dice si la API está lista de verdad (`pipeline/listo.py`), la red, el puerto y las llaves, todo en `compose.yaml`; y al final, el examen de la estación 9 contra el contenedor.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta de la estación. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se va a confirmar).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo el archivo del paso, instrucción por instrucción (o función por función) y con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Los que cambian contenedores, volúmenes o servidores (`docker compose up`/`down`/`restart`, `docker build`, `mundo/servidor.py`, `mundo/api.py`, `pipeline/gate.py promover`) no los corras tú sin decírmelo antes. Nunca `docker system prune`.
4. Corre `python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

Cuando midamos algo (el tamaño de la imagen, la memoria del LLM, el primer token en el contenedor contra el de mi Mac), dime el número real y qué significa, sin redondearlo a favor. Si algo falla, no lo arregles en silencio: muéstrame el error (`docker compose ps`, `docker compose logs <servicio>`), dime tu hipótesis y arreglémoslo juntos. Al final, corre `python verificar.py` completo y cierra la ronda en `taller/progreso.json`.
