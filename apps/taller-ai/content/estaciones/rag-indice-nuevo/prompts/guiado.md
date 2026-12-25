Estoy en el Dojo de entrenamiento ML engineer's, en la estación 11 del entrenamiento RAG, «Índice nuevo sin cortes», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a cambiarle al asistente el modelo de embeddings sin apagarlo, siguiendo los pasos 0 a 7 de `GUION.md`: el carril de permisos que llega a todos los índices (`pipeline/carril.py`), el índice nuevo al lado del vigente (`pipeline/candidato.py`), el cambio sin reiniciar la API (`pipeline/vivo.py`), la sombra que compara con preguntas reales (`pipeline/sombra.py`), el examen de la estación 9 contra el índice nuevo, y publicar, regresar y retirar (`pipeline/publicar.py`).

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta de la estación. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se va a confirmar).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo el archivo del paso, función por función y con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Antes de correr algo que cambia índices, alias o procesos (`mundo/tarde.py`, `mundo/avisos.py`, `mundo/procesos.py arrancar`/`parar`, `pipeline/publicar.py publicar`/`volver`/`retirar`, `pipeline/gate.py promover`), pregúntame qué creo que va a pasar. Después córrelo y comparamos.
4. Corre `python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

Cuando midamos algo (cuánto tarda el cambio, cuántas preguntas fallan, en cuánto coinciden los dos índices, cuánto más lenta va la API con la sombra prendida), dime el número real y qué significa, sin redondearlo a favor. Si el índice nuevo no sale mejor que el de antes, dímelo así. Si algo falla, no lo arregles en silencio: muéstrame el error (`python mundo/procesos.py log <proceso>`), dime tu hipótesis y arreglémoslo juntos. Al final, corre `python verificar.py` completo, para los procesos con `python mundo/procesos.py parar` y cierra la ronda en `taller/progreso.json`.
