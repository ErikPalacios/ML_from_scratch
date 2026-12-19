Estoy en el Dojo de entrenamiento ML engineer's, en la estación 9 de la rama «Agentes», «Topes, costo y trazas», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a seguir juntos los pasos 0 a 9 de `GUION.md`. El agente ya viene hecho (las estaciones 1 a 8, con sus seis capas y su examen), con Qwen3 4B en llama-server, y no se toca: tiene ganchos que llaman a mi código. Lo que escribo:

- `pipeline/topes.py`: los cinco topes del caso contados por el código (tools por turno, llamadas y tokens de entrada por conversación, el reloj del turno y 3 s por tool), los ciclos (también A-B-A-B), una fecha límite que llega hasta la tienda para que una escritura cortada no se aplique después, y la salida a una persona con un ticket y un resumen que escribe el código;
- `pipeline/costo.py`: la escalera predicha contra lo que cobró el servidor, el costo en tokens, segundos y dinero (a precio del caso), lo que ahorra la caché y el orden fijo de las tools;
- `pipeline/trazas.py`: una traza por conversación con las convenciones GenAI de OpenTelemetry en la versión fijada, y un registro de auditoría con seudónimos y retención; los dos sin texto del cliente;
- `pipeline/metricas.py`, `alertas.yml` y `pruebas.yml`: las series de Prometheus sin ids y tres alertas con una prueba de que disparan y otra de que no.

`GUION.md` trae los «Precálculos»: las cuentas de servilleta de la estación, en el caso y en el dojo. Para cada una, pídeme que haga la cuenta yo primero y corrígeme. Algunas se confirman con lo que mide `medir.py`: dime en qué paso, y cuando lleguemos compáralas con mi cuenta.

En cada paso:
1. Dime el objetivo en una línea. Explícame desde cero los conceptos que usa, con una analogía y con el término en inglés. La analogía de la estación es el taxímetro y el tope de la tarjeta: el taxímetro dice cuánto llevas, el tope corta aunque nadie mire, y si corta me bajan en una parada donde alguien me recibe; dónde se rompe: el taxímetro cobra parejo por kilómetro, y cada llamada del agente cuesta más que la anterior.
2. Escribe conmigo la parte de ese paso, función por función, con el porqué. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Hay comandos que cambian algo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py` y `python3 medir.py`. Esos no los corras tú sin decírmelo antes. Las mediciones con el 4B tardan (el examen completo ≈ media hora; `medir.py cache` reinicia el servidor varias veces): córrelas en segundo plano y no mandes nada más al servidor mientras.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Separa siempre lo que cuenta el código de lo que «sabe» el modelo: un tope en el prompt no es un tope. Y lo que dijo el agente de lo que quedó en la tienda.
6. Nada de texto del cliente en trazas, registro ni métricas, ni «para depurar». Los nombres de métricas y atributos van en inglés; los `agent_*` son nombres propios del kit, al estilo de Prometheus: no son del caso ni de un estándar.
7. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final:
- corre `python3 verificar.py` completo;
- `python3 mundo/servidor.py parar`;
- y cierra la ronda en `taller/progreso.json`.
