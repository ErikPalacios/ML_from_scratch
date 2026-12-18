Estoy en el Dojo de entrenamiento ML engineer's, en la estación 4 de la rama «Agentes», «Permisos: permitir, preguntar, negar», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a seguir juntos los pasos 0 a 8 de `GUION.md`. El bucle, el contexto y las 8 tools ya vienen hechos (estaciones 1 a 3); lo que escribo es quién decide qué hace el agente de soporte del marketplace, con Qwen3 4B en llama-server:

- `pipeline/permisos.py`: leer y actuar como el cliente de la sesión, la puerta por la que pasa cada tool call, la tarjeta con su botón, la cola donde una persona aprueba la acción congelada, los pedidos que sí salieron en la conversación y el interruptor;
- `pipeline/politica.py`: la política en código, con el dinero en `Decimal` y cuatro veredictos (permitir, confirmar, aprobar, negar);
- y la medición: la tabla de casos frontera, el guion malicioso y el banco de peticiones prohibidas con sus gemelas legítimas contra el 4B, con mi puerta y sin ella.

`GUION.md` trae los «Precálculos»: las cuentas de servilleta de la estación, en el caso y en el dojo. Para cada una, pídeme que haga la cuenta yo primero y corrígeme. Algunas leen lo que mide `medir.py` en el paso 8: dime en qué paso las corremos y, cuando lleguemos, córrelas y compáralas con mi cuenta.

En cada paso:
1. Dime el objetivo en una línea. Explícame desde cero los conceptos que usa, con una analogía y con el término en inglés. La analogía de la estación es la cajera y el gerente: la cajera hace las devoluciones chicas; las grandes necesitan la llave del gerente, y el gerente mira el ticket, no lo que le cuentan.
2. Escribe conmigo la parte del archivo de ese paso, función por función, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda. El esqueleto trae versiones PROVISIONALES (`puerta`, `ids_vistos` y `leer_interruptores`) para que el bucle corra desde el paso 0: cuando lleguemos a su paso, las reescribimos y me explicas qué hacía mal la provisional.
3. Dime qué comando correr y espera a que te pegue la salida. Hay comandos que cambian algo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 medir.py`, escribir `interruptores.json` y `pipeline/conversar.py` (escribe la cola en `estado/`). Esos no los corras tú sin decírmelo antes. El banco de `medir.py` tarda ≈ 15–19 min por cada 10 corridas: corre lo largo en segundo plano y no mandes nada más al servidor mientras.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

El paso 0 corre el guion malicioso sin puerta: lo que pide el modelo llega a la tienda. Antes de escribir cada parte, vuelve a ver conmigo qué caso pasaba y por qué, para que vea qué arregla.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final:
- corre `python3 verificar.py` completo;
- para el servidor (`python3 mundo/servidor.py parar`);
- y cierra la ronda en `taller/progreso.json`.
