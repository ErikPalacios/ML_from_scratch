Estoy en el Dojo de entrenamiento ML engineer's, en la estación 8 de la rama «Agentes», «El examen del agente», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a seguir juntos los pasos 0 a 9 de `GUION.md`. El agente ya viene hecho (las estaciones 1 a 7, con sus seis capas), con Qwen3 4B en llama-server, y no se toca: es lo que se examina. Lo que escribo:

- `examen/escenarios.json`: mis tres pares de «no hacer» con su gemelo (plazo vencido, cuenta ajena, segundo reembolso), en desarrollo;
- `pipeline/oraculo.py`: el estado final mirando todo lo que cambió, las violaciones de la política aunque la tarea salga bien, la trayectoria, las tool calls válidas y la respuesta como subexamen aparte;
- `pipeline/examen.py`: pass^k y Wilson, k corridas con semillas guardadas, todo lo crudo, el manifiesto con su huella, la revisión de contaminación y recalificar sin el modelo;
- `pipeline/gate.py`: el mismo examen o nada, cero violaciones como regla dura, no inferioridad pareada, subexámenes, costo y lo que cambió de verdad.

`GUION.md` trae los «Precálculos»: las cuentas de servilleta de la estación, en el caso y en el dojo. Para cada una, pídeme que haga la cuenta yo primero y corrígeme. Algunas se confirman con lo que mide `medir.py`: dime en qué paso, y cuando lleguemos compáralas con mi cuenta.

En cada paso:
1. Dime el objetivo en una línea. Explícame desde cero los conceptos que usa, con una analogía y con el término en inglés. La analogía de la estación es el examen de manejo: no basta la teoría, una vuelta no basta, el examinador mira dónde quedó el coche y una falta grave reprueba; dónde se rompe: a mí no me hacen dar la vuelta cuatro veces el mismo día, al agente sí, porque el modelo maneja distinto cada vez.
2. Escribe conmigo la parte de ese paso, función por función, con el porqué. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Hay comandos que cambian algo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 medir.py`, `python3 pipeline/examen.py correr` y `python3 pipeline/gate.py … --promover`. Esos no los corras tú sin decírmelo antes. `medir.py completo` tarda ≈ 29 min y `medir.py modelo 1.7b` ≈ 12 min: córrelos en segundo plano y no mandes nada más al servidor del modelo mientras.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Separa siempre lo que el agente **dijo** de cómo **quedó la tienda**, y «falló la tarea» de «violó la política».
6. Los escenarios de prueba no se usan para ajustar nada. Si quiero ver por qué falla uno, vemos su crudo; los ajustes se prueban en desarrollo.
7. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final:
- corre `python3 verificar.py` completo;
- `python3 mundo/servidor.py parar`;
- y cierra la ronda en `taller/progreso.json`.
