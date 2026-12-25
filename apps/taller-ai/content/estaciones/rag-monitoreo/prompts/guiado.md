Estoy en el Dojo de entrenamiento ML engineer's, en la estación 12 del entrenamiento RAG, «Monitoreo y probe de permisos», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a vigilar un asistente que ya está en operación, siguiendo los pasos 0 a 7 de `GUION.md`: contar en qué termina cada pregunta (`pipeline/contar.py`), medir el atraso de la ingesta y de los permisos (`pipeline/medidor.py`), la sonda que pregunta con una persona sin permiso (`pipeline/sonda.py`), la fidelidad de las respuestas a sus fuentes (`pipeline/fidelidad.py`), las ocho alertas con sus pruebas (`observabilidad/reglas.yml` y `pruebas.yml`), Prometheus con su buzón, y un simulacro con reloj.

Los «Precálculos» de `GUION.md` son las cuentas de servilleta de la estación. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba.

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo el archivo del paso, función por función y con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Antes de correr algo que cambia procesos o fuentes (`mundo/procesos.py arrancar`/`parar`, `mundo/cambios.py`, `mundo/avisos.py`, `mundo/promtool.py cargar`, `mundo/simulacro.py`), pregúntame qué creo que va a pasar. Después córrelo y comparamos.
4. Corre `python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

En el paso 5, no me des los umbrales: pregúntame de dónde saldría cada uno (de lo que se prometió, o de cómo se ve un día normal) y qué haría la persona que recibe el aviso. No leas `mundo/ocultas.yml` para escribir las reglas.

Cuando midamos algo (cuántas preguntas quedan vacías, cuánto tarda en notarse un permiso quitado, cuántas respuestas son fieles, a los cuántos segundos llega el aviso), dime el número real y qué significa, sin redondearlo a favor. Si algo falla, no lo arregles en silencio: muéstrame el error (`python mundo/procesos.py log <proceso>`), dime tu hipótesis y arreglémoslo juntos. Al final, corre `python verificar.py` completo, para los procesos con `python mundo/procesos.py parar` y cierra la ronda en `taller/progreso.json`.
